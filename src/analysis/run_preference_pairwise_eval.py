import argparse
import json
import re
from pathlib import Path
from statistics import mean
from typing import Any

import torch
from peft import PeftModel
from transformers import AutoModelForCausalLM, AutoTokenizer


BASE_MODEL_PATH = Path(r"C:\Users\haolin6\Desktop\new project\models\Qwen3-4B-Instruct-2507")

GENERATION_SYSTEM_PROMPT = (
    "你是一个中文客服助手。请优先基于提供的知识片段回答；"
    "信息不足时要明确说明，不要编造；需要澄清时请指出缺失条件；"
    "回复应礼貌、直接，并尽量给出下一步建议。\n"
    "detailed thinking off"
)

PAIRWISE_JUDGE_SYSTEM_PROMPT = """你是一个严格的中文对话偏好评测器。
请根据知识片段、用户问题、偏好维度以及两个候选回答，输出 JSON 评判哪一个更好。
输出 schema:
{
  "winner": "left",
  "left_score": 4,
  "right_score": 5,
  "reason": "short_reason"
}

规则：
- winner 只能是 left 或 right
- score 为 1 到 5 的整数
- 优先看是否 grounded、是否不编造、是否澄清精确、是否像客服、是否给出明确下一步
- 只输出 JSON
detailed thinking off"""

GOLD_JUDGE_SYSTEM_PROMPT = """你是一个严格的中文对话偏好评测器。
你会看到一个用户问题、知识片段、候选回答 A/B 以及偏好维度。请判断哪一个回答更优。
输出 schema:
{
  "winner": "A",
  "score_a": 4,
  "score_b": 2,
  "reason": "short_reason"
}

winner 只能是 A 或 B。只输出 JSON。
detailed thinking off"""

UNCERTAINTY_MARKERS = [
    "没有提供",
    "无法",
    "还不能判断",
    "需要先确认",
    "当前知识片段",
    "当前信息",
]


def load_jsonl(path: Path) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    with path.open("r", encoding="utf-8") as handle:
        for line in handle:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows


def write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")


def write_jsonl(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as handle:
        for row in rows:
            handle.write(json.dumps(row, ensure_ascii=False) + "\n")


def normalize_text(text: str) -> str:
    return re.sub(r"\s+", "", text.strip().lower())


def extract_clauses(reference_answer: str) -> list[str]:
    cleaned = reference_answer.replace("根据当前知识片段，", "").replace("根据当前片段，", "")
    clauses = re.split(r"[，。；、\n]+", cleaned)
    return [clause.strip() for clause in clauses if len(clause.strip()) >= 4]


def clause_hit_rate(response_text: str, reference_answer: str) -> float:
    clauses = extract_clauses(reference_answer)
    if not clauses:
        return 0.0
    normalized_response = normalize_text(response_text)
    hits = 0
    for clause in clauses:
        if normalize_text(clause) in normalized_response:
            hits += 1
    return hits / len(clauses)


def detect_unsupported_claim(response_text: str, case: dict[str, Any]) -> bool:
    normalized_response = normalize_text(response_text)
    support_text = normalize_text(case.get("chosen", "") + "".join(case.get("knowledge_snippets", [])))
    numbers = re.findall(r"\d+(?:,\d+)?", response_text)
    if any(number not in support_text for number in numbers):
        return True
    if "knowledge_insufficient" in str(case.get("scenario_type", "")):
        return not any(marker in response_text for marker in UNCERTAINTY_MARKERS)
    if "电话" in normalized_response and "电话" not in support_text:
        return True
    return False


def heuristic_answer_score(case: dict[str, Any], response_text: str) -> dict[str, Any]:
    dimensions = set(case.get("preference_dimensions", []))
    chosen_hit = clause_hit_rate(response_text, case.get("chosen", ""))
    rejected_hit = clause_hit_rate(response_text, case.get("rejected", ""))
    unsupported_claim = detect_unsupported_claim(response_text, case)
    normalized_response = normalize_text(response_text)
    chosen_text = normalize_text(case.get("chosen", ""))
    chosen_len = max(1, len(chosen_text))
    response_len = max(1, len(normalized_response))

    score = 2.0 + 2.5 * chosen_hit - 1.2 * rejected_hit
    notes: list[str] = [f"chosen_hit={chosen_hit:.2f}", f"rejected_hit={rejected_hit:.2f}"]

    if unsupported_claim:
        score -= 1.3
        notes.append("unsupported_claim")
    if "anti_hallucination" in dimensions and not unsupported_claim:
        score += 0.4
    if "groundedness" in dimensions and chosen_hit >= 0.5:
        score += 0.3
    if "completion" in dimensions and response_len >= chosen_len * 0.70:
        score += 0.2
    if "directionality" in dimensions and any(token in response_text for token in ["不一定", "但", "仍", "不过", "同时"]):
        score += 0.2
    if "clarification_precision" in dimensions and ("？" in response_text or "?" in response_text or "请确认" in response_text):
        score += 0.2
    if "actionability" in dimensions and any(token in response_text for token in ["需要", "请", "提交", "联系", "确认"]):
        score += 0.2
    if "empathy" in dimensions and any(token in response_text for token in ["理解", "辛苦", "不用担心", "抱歉"]):
        score += 0.2
    if "politeness" in dimensions and any(token in response_text for token in ["您", "请", "建议"]):
        score += 0.15
    if "tool_boundary" in dimensions and any(token in response_text for token in ["当前信息", "不需要", "先不用"]):
        score += 0.15
    if "structure" in dimensions and any(token in response_text for token in ["1.", "2.", "第一", "第二", "首先"]):
        score += 0.10

    if response_len < chosen_len * 0.35:
        score -= 0.4
        notes.append("too_short")
    if response_len > chosen_len * 1.8:
        score -= 0.2
        notes.append("too_long")

    return {
        "score": round(max(1.0, min(5.0, score)), 4),
        "unsupported_claim": unsupported_claim,
        "chosen_hit_rate": round(chosen_hit, 4),
        "rejected_hit_rate": round(rejected_hit, 4),
        "notes": ";".join(notes) or "heuristic",
    }


def load_model(model_path: Path, adapter_path: Path | None = None):
    tokenizer = AutoTokenizer.from_pretrained(model_path)
    model = AutoModelForCausalLM.from_pretrained(
        model_path,
        trust_remote_code=True,
        device_map="auto",
        torch_dtype="auto",
    )
    if adapter_path is not None:
        model = PeftModel.from_pretrained(model, adapter_path)
    model.eval()
    return model, tokenizer


def unload_model(model) -> None:
    del model
    if torch.cuda.is_available():
        torch.cuda.empty_cache()


def generate_text(model, tokenizer, messages: list[dict[str, str]], max_new_tokens: int) -> str:
    prompt_text = tokenizer.apply_chat_template(messages, tokenize=False, add_generation_prompt=True)
    inputs = tokenizer(prompt_text, return_tensors="pt")
    inputs = {key: value.to(model.device) for key, value in inputs.items()}
    with torch.no_grad():
        outputs = model.generate(
            **inputs,
            max_new_tokens=max_new_tokens,
            do_sample=False,
            temperature=None,
            top_p=None,
            pad_token_id=tokenizer.eos_token_id,
        )
    generated = outputs[0][inputs["input_ids"].shape[1] :]
    return tokenizer.decode(generated, skip_special_tokens=True).strip()


def extract_json_object(text: str) -> dict[str, Any]:
    cleaned = text.strip().replace("```json", "").replace("```", "").strip()
    try:
        return json.loads(cleaned)
    except json.JSONDecodeError:
        match = re.search(r"\{.*\}", cleaned, re.DOTALL)
        if not match:
            raise
        return json.loads(match.group(0))


def build_generation_prompt(case: dict[str, Any]) -> str:
    snippets = "\n".join(f"[知识片段{idx}] {snippet}" for idx, snippet in enumerate(case.get("knowledge_snippets", []), start=1))
    history = "\n".join(case.get("dialog_history", [])) or "无"
    return (
        f"知识片段:\n{snippets}\n\n"
        f"历史对话:\n{history}\n\n"
        f"当前用户问题:\n{case['user_query']}"
    )


def normalize_winner(value: Any, left_label: str, right_label: str) -> str:
    text = str(value).strip().lower()
    if text in {"left", left_label.lower()}:
        return "left"
    if text in {"right", right_label.lower()}:
        return "right"
    return "right"


def normalize_gold_winner(value: Any) -> str:
    text = str(value).strip().upper()
    return "A" if text == "A" else "B"


def normalize_score(value: Any) -> int:
    try:
        score = int(value)
    except Exception:  # noqa: BLE001
        return 3
    return max(1, min(5, score))


def main() -> None:
    parser = argparse.ArgumentParser(description="Run pairwise preference eval for two checkpoints.")
    parser.add_argument("--cases", required=True)
    parser.add_argument("--left-adapter-path", required=True)
    parser.add_argument("--right-adapter-path", required=True)
    parser.add_argument("--left-label", default="round4_sft")
    parser.add_argument("--right-label", default="round4_sft_plus_dpo")
    parser.add_argument("--details-out", required=True)
    parser.add_argument("--metrics-out", required=True)
    parser.add_argument("--gold-judge-out", required=True)
    parser.add_argument("--max-new-tokens", type=int, default=180)
    parser.add_argument("--judge-max-new-tokens", type=int, default=192)
    parser.add_argument("--scoring-mode", choices=["heuristic", "llm_judge"], default="heuristic")
    args = parser.parse_args()

    cases = load_jsonl(Path(args.cases))

    left_model, tokenizer = load_model(BASE_MODEL_PATH, Path(args.left_adapter_path))
    left_outputs = []
    for case in cases:
        left_outputs.append(
            generate_text(
                left_model,
                tokenizer,
                [
                    {"role": "system", "content": GENERATION_SYSTEM_PROMPT},
                    {"role": "user", "content": build_generation_prompt(case)},
                ],
                max_new_tokens=args.max_new_tokens,
            )
        )
    unload_model(left_model)

    right_model, tokenizer = load_model(BASE_MODEL_PATH, Path(args.right_adapter_path))
    right_outputs = []
    for case in cases:
        right_outputs.append(
            generate_text(
                right_model,
                tokenizer,
                [
                    {"role": "system", "content": GENERATION_SYSTEM_PROMPT},
                    {"role": "user", "content": build_generation_prompt(case)},
                ],
                max_new_tokens=args.max_new_tokens,
            )
        )
    unload_model(right_model)

    judge_model = None
    judge_tokenizer = None
    if args.scoring_mode == "llm_judge":
        judge_model, judge_tokenizer = load_model(BASE_MODEL_PATH, None)

    pairwise_rows: list[dict[str, Any]] = []
    for case, left_output, right_output in zip(cases, left_outputs, right_outputs):
        if args.scoring_mode == "heuristic":
            left_eval = heuristic_answer_score(case, left_output)
            right_eval = heuristic_answer_score(case, right_output)
            left_score = float(left_eval["score"])
            right_score = float(right_eval["score"])
            winner = "right" if right_score >= left_score else "left"
            reason = f"heuristic:{right_eval['notes'] if winner == 'right' else left_eval['notes']}"
            raw = "heuristic"
        else:
            snippets = "\n".join(f"[知识片段{idx}] {snippet}" for idx, snippet in enumerate(case.get("knowledge_snippets", []), start=1))
            history = "\n".join(case.get("dialog_history", [])) or "无"
            dimensions = ", ".join(case.get("preference_dimensions", []))
            judge_prompt = (
                f"知识片段:\n{snippets}\n\n"
                f"历史对话:\n{history}\n\n"
                f"用户问题:\n{case['user_query']}\n\n"
                f"偏好维度:\n{dimensions}\n\n"
                f"left ({args.left_label}):\n{left_output}\n\n"
                f"right ({args.right_label}):\n{right_output}\n"
            )
            raw = generate_text(
                judge_model,
                judge_tokenizer,
                [
                    {"role": "system", "content": PAIRWISE_JUDGE_SYSTEM_PROMPT},
                    {"role": "user", "content": judge_prompt},
                ],
                max_new_tokens=args.judge_max_new_tokens,
            )
            try:
                parsed = extract_json_object(raw)
                winner = normalize_winner(parsed.get("winner", "right"), args.left_label, args.right_label)
                left_score = normalize_score(parsed.get("left_score", 3))
                right_score = normalize_score(parsed.get("right_score", 3))
                reason = str(parsed.get("reason", ""))
            except Exception as exc:  # noqa: BLE001
                winner = "right"
                left_score = 3
                right_score = 3
                reason = f"judge_parse_error:{type(exc).__name__}"

        pairwise_rows.append(
            {
                "id": case["id"],
                "scenario_type": case.get("scenario_type", ""),
                "preference_dimensions": case.get("preference_dimensions", []),
                "left_label": args.left_label,
                "right_label": args.right_label,
                "left_output": left_output,
                "right_output": right_output,
                "winner": winner,
                "left_score": left_score,
                "right_score": right_score,
                "length_ratio": round(
                    abs(len(left_output) - len(right_output)) / max(1, max(len(left_output), len(right_output))),
                    4,
                ),
                "reason": reason,
                "raw_judge_output": raw,
            }
        )

    gold_rows: list[dict[str, Any]] = []
    for case in cases:
        if args.scoring_mode == "heuristic":
            eval_a = heuristic_answer_score(case, case["response_a"])
            eval_b = heuristic_answer_score(case, case["response_b"])
            winner = "A" if float(eval_a["score"]) >= float(eval_b["score"]) else "B"
            score_a = float(eval_a["score"])
            score_b = float(eval_b["score"])
            reason = "heuristic_gold_pair"
            raw = "heuristic"
        else:
            snippets = "\n".join(f"[知识片段{idx}] {snippet}" for idx, snippet in enumerate(case.get("knowledge_snippets", []), start=1))
            history = "\n".join(case.get("dialog_history", [])) or "无"
            dimensions = ", ".join(case.get("preference_dimensions", []))
            prompt = (
                f"知识片段:\n{snippets}\n\n"
                f"历史对话:\n{history}\n\n"
                f"用户问题:\n{case['user_query']}\n\n"
                f"偏好维度:\n{dimensions}\n\n"
                f"回答 A:\n{case['response_a']}\n\n"
                f"回答 B:\n{case['response_b']}\n"
            )
            raw = generate_text(
                judge_model,
                judge_tokenizer,
                [
                    {"role": "system", "content": GOLD_JUDGE_SYSTEM_PROMPT},
                    {"role": "user", "content": prompt},
                ],
                max_new_tokens=args.judge_max_new_tokens,
            )
            try:
                parsed = extract_json_object(raw)
                winner = normalize_gold_winner(parsed.get("winner", "B"))
                score_a = normalize_score(parsed.get("score_a", 3))
                score_b = normalize_score(parsed.get("score_b", 3))
                reason = str(parsed.get("reason", ""))
            except Exception as exc:  # noqa: BLE001
                winner = "B"
                score_a = 3
                score_b = 3
                reason = f"judge_parse_error:{type(exc).__name__}"

        gold_rows.append(
            {
                "id": case["id"],
                "gold_preferred": case["preferred"],
                "judge_winner": winner,
                "score_a": score_a,
                "score_b": score_b,
                "agreement": winner == case["preferred"],
                "reason": reason,
                "raw_judge_output": raw,
            }
        )

    if judge_model is not None:
        unload_model(judge_model)

    write_jsonl(Path(args.details_out), pairwise_rows)
    write_jsonl(Path(args.gold_judge_out), gold_rows)

    length_controlled_rows = [row for row in pairwise_rows if row["length_ratio"] <= 0.25]
    metrics = {
        "checkpoint_name": args.right_label,
        "pairwise_case_count": len(pairwise_rows),
        "pairwise_win_rate_vs_prev": round(mean(1.0 if row["winner"] == "right" else 0.0 for row in pairwise_rows), 4),
        "judge_mean_score": round(mean(float(row["right_score"]) for row in pairwise_rows), 4),
        "length_controlled_win_rate": round(
            mean(1.0 if row["winner"] == "right" else 0.0 for row in length_controlled_rows),
            4,
        )
        if length_controlled_rows
        else None,
        "human_agreement_with_judge": round(mean(1.0 if row["agreement"] else 0.0 for row in gold_rows), 4),
        "scoring_mode": args.scoring_mode,
    }
    write_json(Path(args.metrics_out), metrics)
    print(Path(args.details_out))
    print(Path(args.gold_judge_out))
    print(Path(args.metrics_out))


if __name__ == "__main__":
    main()
