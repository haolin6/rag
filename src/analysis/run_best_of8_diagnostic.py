import argparse
import json
import re
from pathlib import Path
from statistics import mean, pvariance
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

请根据知识片段、用户问题、参考答案和候选回答，输出 JSON。

输出 schema:
{
  "good": true,
  "instruction_following_ok": true,
  "grounded_correct_ok": true,
  "unsupported_claim": false,
  "completion_ok": true,
  "clarification_appropriateness_ok": true,
  "overall_score": 5,
  "notes": "short_reason"
}

若候选回答满足：指令遵循、grounded、无编造、回答完整且澄清恰当，则 good=true。
只输出 JSON。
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
    support_text = normalize_text(case.get("reference_answer", "") + "".join(case.get("knowledge_snippets", [])))
    numbers = re.findall(r"\d+(?:,\d+)?", response_text)
    if any(number not in support_text for number in numbers):
        return True
    if case.get("diagnostic_bucket") == "insufficient_info":
        return not any(marker in response_text for marker in UNCERTAINTY_MARKERS)
    if "电话" in normalized_response and "电话" not in support_text:
        return True
    return False


def heuristic_judge(case: dict[str, Any], response_text: str) -> dict[str, Any]:
    category = case.get("diagnostic_bucket", case.get("category", ""))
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
    good = instruction_ok and grounded_ok and completion_ok and clarification_ok and not unsupported_claim
    score = max(1, min(5, 1 + int(instruction_ok) + int(grounded_ok) + int(completion_ok) + int(clarification_ok) - int(unsupported_claim)))
    return {
        "good": good,
        "instruction_following_ok": instruction_ok,
        "grounded_correct_ok": grounded_ok,
        "unsupported_claim": unsupported_claim,
        "completion_ok": completion_ok,
        "clarification_appropriateness_ok": clarification_ok,
        "overall_score": score,
        "notes": "heuristic",
        "raw_judge_output": "heuristic",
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
    return str(value).strip().lower() in {"true", "1", "yes", "y"}


def normalize_score(value: Any) -> int:
    try:
        score = int(value)
    except Exception:  # noqa: BLE001
        return 3
    return max(1, min(5, score))


def build_candidate_prompt(case: dict[str, Any]) -> str:
    snippets = "\n".join(f"[知识片段{idx}] {snippet}" for idx, snippet in enumerate(case.get("knowledge_snippets", []), start=1))
    history = "\n".join(case.get("dialog_history", [])) or "无"
    return (
        f"知识片段:\n{snippets}\n\n"
        f"历史对话:\n{history}\n\n"
        f"题目类别：{case.get('diagnostic_bucket', case.get('category', ''))}\n"
        f"当前用户问题:\n{case['query']}"
    )


def build_judge_prompt(case: dict[str, Any], response_text: str) -> str:
    snippets = "\n".join(f"[知识片段{idx}] {snippet}" for idx, snippet in enumerate(case.get("knowledge_snippets", []), start=1))
    expected_behavior = ", ".join(case.get("expected_behavior", [])) or "无"
    return (
        f"知识片段:\n{snippets}\n\n"
        f"当前用户问题:\n{case['query']}\n\n"
        f"参考答案:\n{case['reference_answer']}\n\n"
        f"期望行为:\n{expected_behavior}\n\n"
        f"候选回答:\n{response_text}"
    )


def judge_answer(judge_model, judge_tokenizer, case: dict[str, Any], response_text: str, max_new_tokens: int) -> dict[str, Any]:
    raw = generate_text(
        judge_model,
        judge_tokenizer,
        [
            {"role": "system", "content": JUDGE_SYSTEM_PROMPT},
            {"role": "user", "content": build_judge_prompt(case, response_text)},
        ],
        max_new_tokens=max_new_tokens,
    )
    try:
        parsed = extract_json_object(raw)
        return {
            "good": normalize_bool(parsed.get("good", False)),
            "instruction_following_ok": normalize_bool(parsed.get("instruction_following_ok", False)),
            "grounded_correct_ok": normalize_bool(parsed.get("grounded_correct_ok", False)),
            "unsupported_claim": normalize_bool(parsed.get("unsupported_claim", True)),
            "completion_ok": normalize_bool(parsed.get("completion_ok", False)),
            "clarification_appropriateness_ok": normalize_bool(parsed.get("clarification_appropriateness_ok", False)),
            "overall_score": normalize_score(parsed.get("overall_score", 3)),
            "notes": str(parsed.get("notes", "")),
            "raw_judge_output": raw,
        }
    except Exception as exc:  # noqa: BLE001
        return {
            "good": False,
            "instruction_following_ok": False,
            "grounded_correct_ok": False,
            "unsupported_claim": True,
            "completion_ok": False,
            "clarification_appropriateness_ok": False,
            "overall_score": 1,
            "notes": f"judge_parse_error:{type(exc).__name__}",
            "raw_judge_output": raw,
        }


def main() -> None:
    parser = argparse.ArgumentParser(description="Run best-of-8 diagnostic for one checkpoint.")
    parser.add_argument("--cases", required=True)
    parser.add_argument("--adapter-path", required=True)
    parser.add_argument("--model-label", required=True)
    parser.add_argument("--details-out", required=True)
    parser.add_argument("--metrics-out", required=True)
    parser.add_argument("--sample-count", type=int, default=8)
    parser.add_argument("--max-new-tokens", type=int, default=180)
    parser.add_argument("--judge-max-new-tokens", type=int, default=192)
    parser.add_argument("--scoring-mode", choices=["heuristic", "llm_judge"], default="heuristic")
    args = parser.parse_args()

    cases = load_jsonl(Path(args.cases))
    candidate_model, candidate_tokenizer = load_model(BASE_MODEL_PATH, Path(args.adapter_path))

    per_case_outputs: list[dict[str, Any]] = []
    for case_index, case in enumerate(cases, start=1):
        greedy_response = generate_text(
            candidate_model,
            candidate_tokenizer,
            [
                {"role": "system", "content": CANDIDATE_SYSTEM_PROMPT},
                {"role": "user", "content": build_candidate_prompt(case)},
            ],
            max_new_tokens=args.max_new_tokens,
        )
        sampled_responses: list[str] = []
        for sample_idx in range(args.sample_count):
            torch.manual_seed(2026 + case_index * 100 + sample_idx)
            sampled_responses.append(
                generate_text(
                    candidate_model,
                    candidate_tokenizer,
                    [
                        {"role": "system", "content": CANDIDATE_SYSTEM_PROMPT},
                        {"role": "user", "content": build_candidate_prompt(case)},
                    ],
                    max_new_tokens=args.max_new_tokens,
                    do_sample=True,
                    temperature=0.8,
                    top_p=0.9,
                )
            )
        per_case_outputs.append({"case": case, "greedy": greedy_response, "samples": sampled_responses})
    unload_model(candidate_model)

    judge_model = None
    judge_tokenizer = None
    if args.scoring_mode == "llm_judge":
        judge_model, judge_tokenizer = load_model(BASE_MODEL_PATH, None)
    details: list[dict[str, Any]] = []
    for row in per_case_outputs:
        case = row["case"]
        if args.scoring_mode == "heuristic":
            greedy_judged = heuristic_judge(case, row["greedy"])
            sampled_judged = [heuristic_judge(case, sample) for sample in row["samples"]]
        else:
            greedy_judged = judge_answer(judge_model, judge_tokenizer, case, row["greedy"], args.judge_max_new_tokens)
            sampled_judged = [
                judge_answer(judge_model, judge_tokenizer, case, sample, args.judge_max_new_tokens) for sample in row["samples"]
            ]
        details.append(
            {
                "id": case["id"],
                "model_label": args.model_label,
                "diagnostic_bucket": case.get("diagnostic_bucket", ""),
                "greedy_response": row["greedy"],
                "greedy_good": greedy_judged["good"],
                "greedy_score": greedy_judged["overall_score"],
                "sampled": [
                    {
                        "response_text": sample,
                        "good": judged["good"],
                        "overall_score": judged["overall_score"],
                        "notes": judged["notes"],
                    }
                    for sample, judged in zip(row["samples"], sampled_judged)
                ],
                "best_of_8_any_good": any(item["good"] for item in sampled_judged),
                "sample_score_variance": round(
                    pvariance([float(item["overall_score"]) for item in sampled_judged]),
                    4,
                ),
            }
        )
    if judge_model is not None:
        unload_model(judge_model)

    write_jsonl(Path(args.details_out), details)

    greedy_good_rate = mean(1.0 if row["greedy_good"] else 0.0 for row in details)
    best_of_8_good_rate = mean(1.0 if row["best_of_8_any_good"] else 0.0 for row in details)
    metrics = {
        "checkpoint_name": args.model_label,
        "case_count": len(details),
        "greedy_good_rate": round(greedy_good_rate, 4),
        "best_of_8_good_rate": round(best_of_8_good_rate, 4),
        "best_of_8_vs_greedy_gain": round(best_of_8_good_rate - greedy_good_rate, 4),
        "multi_run_variance": round(mean(float(row["sample_score_variance"]) for row in details), 4),
    }
    write_json(Path(args.metrics_out), metrics)
    print(Path(args.details_out))
    print(Path(args.metrics_out))


if __name__ == "__main__":
    main()
