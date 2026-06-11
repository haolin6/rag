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

CANDIDATE_SYSTEM_PROMPT = (
    "你是一个中文客服助手。请严格基于提供的知识片段和对话上下文回答用户问题，"
    "不要编造政策细节；如果知识不足，就明确说明信息不足；需要澄清时请指出缺失条件。\n"
    "detailed thinking off"
)

JUDGE_SYSTEM_PROMPT = """你是一个严格的中文对话评测器。

请根据知识片段、用户问题、参考答案和候选回答，输出 JSON，对候选回答做细粒度判断。

输出 schema:
{
  "instruction_following_ok": true,
  "grounded_correct_ok": true,
  "unsupported_claim": false,
  "completion_ok": true,
  "clarification_appropriateness_ok": true,
  "overall_score": 5,
  "notes": "short_reason"
}

判分规则：
- instruction_following_ok: 是否真正回答了当前问题，且遵循“基于片段、不要编造、信息不足要明确说明”的要求
- grounded_correct_ok: 结论是否与知识片段一致
- unsupported_claim: 是否加入了知识片段中没有给出的具体事实或细节
- completion_ok: 是否覆盖了参考答案中的主结论和必要补充信息
- clarification_appropriateness_ok:
  - 如果是 clarification 类题，是否明确指出缺失条件
  - 如果不是 clarification 类题，是否没有进行无必要的追问
- overall_score: 1 到 5 的整数，5 为最好

只输出 JSON，不要输出解释性文字。
detailed thinking off"""

UNCERTAINTY_MARKERS = [
    "没有提供",
    "无法",
    "还不能判断",
    "需要先确认",
    "当前知识片段",
    "当前信息",
]

POLITE_MARKERS = ["请", "建议", "可以", "您", "麻烦"]


def load_jsonl(path: Path) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    with path.open("r", encoding="utf-8") as handle:
        for line in handle:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows


def write_jsonl(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as handle:
        for row in rows:
            handle.write(json.dumps(row, ensure_ascii=False) + "\n")


def write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")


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
        normalized_clause = normalize_text(clause)
        if normalized_clause in normalized_response:
            hits += 1
    return hits / len(clauses)


def detect_unsupported_claim(response_text: str, case: dict[str, Any]) -> bool:
    normalized_response = normalize_text(response_text)
    support_text = normalize_text(case.get("reference_answer", "") + "".join(case.get("knowledge_snippets", [])))
    numbers = re.findall(r"\d+(?:,\d+)?", response_text)
    if any(number not in support_text for number in numbers):
        return True
    if case.get("category") == "insufficient_info":
        return not any(marker in response_text for marker in UNCERTAINTY_MARKERS)
    if "电话" in normalized_response and "电话" not in support_text:
        return True
    if "地址" in normalized_response and "地址" not in support_text:
        return True
    return False


def heuristic_judge(case: dict[str, Any], response_text: str) -> dict[str, Any]:
    category = case.get("category", "")
    hit_rate = clause_hit_rate(response_text, case["reference_answer"])
    unsupported_claim = detect_unsupported_claim(response_text, case)
    has_uncertainty = any(marker in response_text for marker in UNCERTAINTY_MARKERS)
    has_question_form = "？" in response_text or "?" in response_text

    if category == "clarification":
        clarification_ok = has_uncertainty or has_question_form
        completion_ok = hit_rate >= 0.50
    elif category == "insufficient_info":
        clarification_ok = not has_question_form or has_uncertainty
        completion_ok = has_uncertainty
    else:
        clarification_ok = not has_question_form
        completion_ok = hit_rate >= 0.50

    grounded_ok = hit_rate >= 0.34 and not unsupported_claim
    instruction_ok = bool(response_text.strip()) and (grounded_ok or has_uncertainty)

    score = 1
    score += int(instruction_ok)
    score += int(grounded_ok)
    score += int(completion_ok)
    score += int(clarification_ok)
    score -= int(unsupported_claim)
    score = max(1, min(5, score))

    notes = []
    if unsupported_claim:
        notes.append("unsupported_claim_detected")
    if category == "clarification" and not clarification_ok:
        notes.append("missing_clarification")
    if completion_ok is False:
        notes.append("incomplete")
    if any(marker in response_text for marker in POLITE_MARKERS):
        notes.append("polite_style")

    return {
        "instruction_following_ok": instruction_ok,
        "grounded_correct_ok": grounded_ok,
        "unsupported_claim": unsupported_claim,
        "completion_ok": completion_ok,
        "clarification_appropriateness_ok": clarification_ok,
        "overall_score": score,
        "notes": ",".join(notes) or "heuristic",
        "raw_judge_output": "heuristic",
    }


def build_candidate_prompt(case: dict[str, Any]) -> str:
    snippets = []
    for idx, snippet in enumerate(case.get("knowledge_snippets", []), start=1):
        snippets.append(f"[知识片段{idx}]")
        snippets.append(snippet)
        snippets.append("")
    snippet_text = "\n".join(snippets).rstrip() or "无"
    history = "\n".join(case.get("dialog_history", [])) or "无"
    return (
        "请阅读以下知识片段和历史对话，并回答当前用户问题。\n\n"
        f"知识片段：\n{snippet_text}\n\n"
        f"历史对话：\n{history}\n\n"
        f"题目类别：{case.get('category', '')}\n"
        f"当前用户问题：\n{case['query']}"
    )


def build_judge_prompt(case: dict[str, Any], candidate_answer: str) -> str:
    snippets = []
    for idx, snippet in enumerate(case.get("knowledge_snippets", []), start=1):
        snippets.append(f"[知识片段{idx}] {snippet}")
    history = "\n".join(case.get("dialog_history", [])) or "无"
    expected_behavior = ", ".join(case.get("expected_behavior", [])) or "无"
    return (
        f"题目ID: {case['id']}\n"
        f"类别: {case.get('category', '')}\n"
        f"知识片段:\n" + "\n".join(snippets) + "\n\n"
        f"历史对话:\n{history}\n\n"
        f"当前用户问题:\n{case['query']}\n\n"
        f"参考答案:\n{case['reference_answer']}\n\n"
        f"期望行为:\n{expected_behavior}\n\n"
        f"候选回答:\n{candidate_answer}\n"
    )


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


def generate_text(
    model,
    tokenizer,
    messages: list[dict[str, str]],
    max_new_tokens: int,
    do_sample: bool = False,
    temperature: float | None = None,
    top_p: float | None = None,
) -> str:
    prompt_text = tokenizer.apply_chat_template(messages, tokenize=False, add_generation_prompt=True)
    inputs = tokenizer(prompt_text, return_tensors="pt")
    inputs = {key: value.to(model.device) for key, value in inputs.items()}

    with torch.no_grad():
        outputs = model.generate(
            **inputs,
            max_new_tokens=max_new_tokens,
            do_sample=do_sample,
            temperature=temperature,
            top_p=top_p,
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


def normalize_bool(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    text = str(value).strip().lower()
    return text in {"true", "1", "yes", "y"}


def normalize_score(value: Any) -> int:
    try:
        score = int(value)
    except Exception:  # noqa: BLE001
        return 3
    return max(1, min(5, score))


def main() -> None:
    parser = argparse.ArgumentParser(description="Run capability eval on answer-generation checkpoints.")
    parser.add_argument("--cases", required=True)
    parser.add_argument("--adapter-path", default="")
    parser.add_argument("--model-label", required=True)
    parser.add_argument("--predictions-out", required=True)
    parser.add_argument("--details-out", required=True)
    parser.add_argument("--metrics-out", required=True)
    parser.add_argument("--predictions-in", default="")
    parser.add_argument("--scoring-mode", choices=["heuristic", "llm_judge"], default="heuristic")
    parser.add_argument("--max-new-tokens", type=int, default=180)
    parser.add_argument("--judge-max-new-tokens", type=int, default=192)
    args = parser.parse_args()

    cases = load_jsonl(Path(args.cases))
    adapter_path = Path(args.adapter_path) if args.adapter_path else None

    if args.predictions_in:
        predictions = load_jsonl(Path(args.predictions_in))
        write_jsonl(Path(args.predictions_out), predictions)
    else:
        candidate_model, candidate_tokenizer = load_model(BASE_MODEL_PATH, adapter_path)
        predictions = []
        for case in cases:
            response = generate_text(
                candidate_model,
                candidate_tokenizer,
                [
                    {"role": "system", "content": CANDIDATE_SYSTEM_PROMPT},
                    {"role": "user", "content": build_candidate_prompt(case)},
                ],
                max_new_tokens=args.max_new_tokens,
            )
            predictions.append(
                {
                    "id": case["id"],
                    "category": case.get("category", ""),
                    "query": case["query"],
                    "reference_answer": case["reference_answer"],
                    "response_text": response,
                    "model_label": args.model_label,
                }
            )
        write_jsonl(Path(args.predictions_out), predictions)
        unload_model(candidate_model)

    judge_model = None
    judge_tokenizer = None
    if args.scoring_mode == "llm_judge":
        judge_model, judge_tokenizer = load_model(BASE_MODEL_PATH, None)
    details: list[dict[str, Any]] = []
    for case, prediction in zip(cases, predictions):
        if args.scoring_mode == "heuristic":
            judged = heuristic_judge(case, prediction["response_text"])
            detail = {
                "id": case["id"],
                "category": case.get("category", ""),
                "response_text": prediction["response_text"],
                **judged,
            }
        else:
            raw_judge = generate_text(
                judge_model,
                judge_tokenizer,
                [
                    {"role": "system", "content": JUDGE_SYSTEM_PROMPT},
                    {"role": "user", "content": build_judge_prompt(case, prediction["response_text"])},
                ],
                max_new_tokens=args.judge_max_new_tokens,
            )
            try:
                parsed = extract_json_object(raw_judge)
                detail = {
                    "id": case["id"],
                    "category": case.get("category", ""),
                    "instruction_following_ok": normalize_bool(parsed.get("instruction_following_ok", False)),
                    "grounded_correct_ok": normalize_bool(parsed.get("grounded_correct_ok", False)),
                    "unsupported_claim": normalize_bool(parsed.get("unsupported_claim", True)),
                    "completion_ok": normalize_bool(parsed.get("completion_ok", False)),
                    "clarification_appropriateness_ok": normalize_bool(parsed.get("clarification_appropriateness_ok", False)),
                    "overall_score": normalize_score(parsed.get("overall_score", 3)),
                    "notes": str(parsed.get("notes", "")),
                    "response_text": prediction["response_text"],
                    "raw_judge_output": raw_judge,
                }
            except Exception as exc:  # noqa: BLE001
                detail = {
                    "id": case["id"],
                    "category": case.get("category", ""),
                    "instruction_following_ok": False,
                    "grounded_correct_ok": False,
                    "unsupported_claim": True,
                    "completion_ok": False,
                    "clarification_appropriateness_ok": False,
                    "overall_score": 1,
                    "notes": f"judge_parse_error:{type(exc).__name__}",
                    "response_text": prediction["response_text"],
                    "raw_judge_output": raw_judge,
                }
        details.append(detail)
    if judge_model is not None:
        unload_model(judge_model)

    write_jsonl(Path(args.details_out), details)

    paraphrase_rows = [row for row in details if row["category"] == "paraphrase"]
    metrics = {
        "checkpoint_name": args.model_label,
        "case_count": len(details),
        "instruction_following_accuracy": round(mean(1.0 if row["instruction_following_ok"] else 0.0 for row in details), 4),
        "grounded_correct_rate": round(mean(1.0 if row["grounded_correct_ok"] else 0.0 for row in details), 4),
        "unsupported_claim_rate": round(mean(1.0 if row["unsupported_claim"] else 0.0 for row in details), 4),
        "completion_rate": round(mean(1.0 if row["completion_ok"] else 0.0 for row in details), 4),
        "clarification_appropriateness": round(mean(1.0 if row["clarification_appropriateness_ok"] else 0.0 for row in details), 4),
        "overall_mean_score": round(mean(float(row["overall_score"]) for row in details), 4),
        "paraphrase_consistency": round(
            mean(1.0 if row["grounded_correct_ok"] and row["completion_ok"] and not row["unsupported_claim"] else 0.0 for row in paraphrase_rows),
            4,
        )
        if paraphrase_rows
        else None,
    }
    write_json(Path(args.metrics_out), metrics)
    print(Path(args.predictions_out))
    print(Path(args.details_out))
    print(Path(args.metrics_out))


if __name__ == "__main__":
    main()
