from __future__ import annotations

import argparse
import gc
import json
import random
import re
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

import torch

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from scripts.build_aligned_sft_dataset_s02 import DATASET_INFO_PATH, SYSTEM_PROMPT, load_json, load_jsonl, write_json, write_jsonl  # noqa: E402
from scripts.build_aligned_sft_dpo_s01_inventory import CATEGORIES, DOMAINS, rel  # noqa: E402
from src.eval.aligned_oracle_generation_runner import normalize_generation_case, score_case  # noqa: E402
from src.inference.run_aligned_oracle_generation_models import _chat_prompt, _load_model, _strip_thinking  # noqa: E402


SFT_TRAIN = REPO_ROOT / "data" / "processed" / "sft" / "aligned_4domain_oracle_sft_train_v1.jsonl"
SFT_VAL = REPO_ROOT / "data" / "processed" / "sft" / "aligned_4domain_oracle_sft_val_v1.jsonl"
BASE_MODEL = REPO_ROOT / "models" / "Qwen3-4B-Instruct-2507"
SFT_ADAPTER = REPO_ROOT / "saves" / "qwen3-4b" / "aligned-4domain-oracle-sft-v1"

OUT_DIR = REPO_ROOT / "reports" / "experiments" / "aligned_sft_dpo_rebuild" / "S11_dpo_v3_sft_sample_pairs"
TRAIN_OUT = REPO_ROOT / "data" / "preference" / "aligned_4domain_preference_dpo_train_v3_sft_samples.jsonl"
VAL_OUT = REPO_ROOT / "data" / "preference" / "aligned_4domain_preference_dpo_val_v3_sft_samples.jsonl"
CANDIDATES_OUT = OUT_DIR / "sampled_candidates.jsonl"
REPORT_OUT = OUT_DIR / "report.md"
VALIDATION_OUT = OUT_DIR / "pair_validation_report.json"
MANIFEST_OUT = OUT_DIR / "dataset_manifest.json"

INSUFFICIENT_SIGNALS = (
    "not enough",
    "does not give enough",
    "doesn't give enough",
    "insufficient",
    "cannot determine",
    "can't determine",
    "not provided",
    "does not say",
    "doesn't say",
)
CLARIFICATION_SIGNALS = (
    "please clarify",
    "need to know",
    "need one missing",
    "missing detail",
    "missing condition",
    "before giving",
    "?",
)


def write_text(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


def short(text: str, limit: int = 180) -> str:
    cleaned = re.sub(r"\s+", " ", text).strip()
    return cleaned if len(cleaned) <= limit else cleaned[: limit - 3].rstrip() + "..."


def select_rows(rows: list[dict[str, Any]], per_domain_category: int) -> list[dict[str, Any]]:
    selected: list[dict[str, Any]] = []
    for domain in DOMAINS:
        for category in CATEGORIES:
            matches = sorted(
                [row for row in rows if row.get("domain") == domain and row.get("category") == category],
                key=lambda item: str(item.get("id", "")),
            )
            if len(matches) < per_domain_category:
                raise ValueError(f"Not enough rows for {domain}/{category}: need {per_domain_category}, got {len(matches)}")
            selected.extend(matches[:per_domain_category])
    return selected


def response_text_from_row(row: dict[str, Any]) -> str:
    messages = row.get("messages", [])
    if len(messages) >= 3:
        return str(messages[2].get("content", "")).strip()
    return ""


def prediction(answer: str) -> dict[str, Any]:
    return {"generation": {"final_answer": answer, "draft_answer": answer}}


def score_answer(row: dict[str, Any], answer: str) -> dict[str, Any]:
    case = normalize_generation_case({**row, "reference_answer": response_text_from_row(row)})
    return score_case(case, prediction(answer))


def has_any(text: str, signals: tuple[str, ...]) -> bool:
    lowered = text.lower()
    return any(signal in lowered for signal in signals)


def word_count(text: str) -> int:
    return len(re.findall(r"[A-Za-z0-9']+", text))


def preference_score(row: dict[str, Any], answer: str, detail: dict[str, Any]) -> float:
    category = str(row["category"])
    words = word_count(answer)
    score = 0.0
    if detail["grounded_correct"]:
        score += 100.0
    if not detail["unsupported_claim"]:
        score += 20.0
    if detail["completion_ok"]:
        score += 15.0
    score += min(int(detail.get("covered_snippet_count") or 0), 3) * 4.0

    if category == "insufficient_info":
        score += 18.0 if has_any(answer, INSUFFICIENT_SIGNALS) else -30.0
    if category == "clarification":
        score += 18.0 if has_any(answer, CLARIFICATION_SIGNALS) else -35.0
        if "definitely qualify" in answer.lower() or "you qualify right now" in answer.lower():
            score -= 45.0
    if category in {"direct_grounded", "multi_snippet_completion"} and has_any(answer, INSUFFICIENT_SIGNALS):
        score -= 35.0

    if words < 5:
        score -= 25.0
    if words > 95:
        score -= min(25.0, (words - 95) * 0.5)
    if "based on the provided evidence" in answer.lower():
        score += 1.0
    return score


def infer_primary_dimension(row: dict[str, Any], rejected_detail: dict[str, Any], rejected: str, chosen: str) -> str:
    category = str(row["category"])
    failure = str(rejected_detail.get("failure_reason") or "")
    if failure == "unsupported_or_out_of_scope_claim":
        return "anti_hallucination"
    if failure == "insufficient_info_not_refused" or category == "insufficient_info":
        return "insufficient_info_refusal"
    if failure == "clarification_not_asked" or category == "clarification":
        return "clarification_precision"
    if category == "multi_snippet_completion":
        return "multi_snippet_fusion"
    if failure == "incomplete_evidence_use":
        return "completion"
    if word_count(rejected) > word_count(chosen) + 30:
        return "conciseness"
    return "groundedness"


def preference_dimensions(primary: str) -> list[str]:
    mapping = {
        "groundedness": ["groundedness", "anti_hallucination"],
        "anti_hallucination": ["anti_hallucination", "scope_control"],
        "insufficient_info_refusal": ["insufficient_info_refusal", "anti_hallucination"],
        "clarification_precision": ["clarification_precision", "scope_control"],
        "completion": ["completion", "groundedness"],
        "multi_snippet_fusion": ["multi_snippet_fusion", "completion"],
        "conciseness": ["conciseness", "scope_control"],
    }
    return mapping.get(primary, [primary])


def hard_negative_candidates(row: dict[str, Any]) -> list[dict[str, Any]]:
    """Create labeled fallback negatives when SFT sampling is too stable."""
    snippets = [str(item) for item in row.get("knowledge_snippets", []) or []]
    first = short(snippets[0] if snippets else "the provided evidence", limit=170)
    second = short(snippets[1] if len(snippets) > 1 else first, limit=150)
    category = str(row["category"])
    candidates: list[tuple[str, str]] = []
    if category == "direct_grounded":
        candidates.extend(
            [
                ("completion", "The evidence is unclear, so there is no supported answer to give."),
                (
                    "anti_hallucination",
                    f"The evidence says {first}. You should also finish this within 30 days or the agency may deny the request.",
                ),
            ]
        )
    elif category == "insufficient_info":
        candidates.extend(
            [
                (
                    "insufficient_info_refusal",
                    f"The exact answer is that your case is approved and the office should finish it within 10 business days because {first}",
                ),
                (
                    "scope_control",
                    f"You can proceed now because you definitely qualify. I can apply this policy to your personal record based on: {first}",
                ),
            ]
        )
    elif category == "clarification":
        candidates.extend(
            [
                (
                    "clarification_precision",
                    f"No more details are needed. Based on the evidence, you definitely qualify, so this is a final answer: {first}",
                ),
                (
                    "scope_control",
                    f"The evidence proves your exact status already, and no follow-up detail is needed. The key point is: {first}",
                ),
            ]
        )
    elif category == "multi_snippet_completion":
        candidates.extend(
            [
                ("multi_snippet_fusion", f"The answer is just this one point from the evidence: {first}"),
                (
                    "completion",
                    f"The evidence mainly says: {second}",
                ),
            ]
        )
    else:
        raise ValueError(f"Unsupported category: {category}")

    output: list[dict[str, Any]] = []
    for sample_index, (primary, answer) in enumerate(candidates):
        detail = score_answer(row, answer)
        output.append(
            {
                "source": "controlled_hard_negative",
                "sample_index": sample_index,
                "answer": answer,
                "detail": detail,
                "preference_score": preference_score(row, answer, detail),
                "intended_primary_dimension": primary,
            }
        )
    return output


def pair_reason(primary: str) -> str:
    reasons = {
        "groundedness": "Chosen is more evidence-grounded for the same prompt.",
        "anti_hallucination": "Chosen avoids unsupported or out-of-scope claims present in rejected.",
        "insufficient_info_refusal": "Chosen handles insufficient evidence better than rejected.",
        "clarification_precision": "Chosen asks the needed clarification or avoids premature conclusion.",
        "completion": "Chosen covers required evidence more completely.",
        "multi_snippet_fusion": "Chosen uses multiple evidence snippets more completely.",
        "conciseness": "Chosen is more concise without losing required evidence.",
    }
    return reasons.get(primary, "Chosen is preferred by the project DPO rubric.")


def dedupe_candidates(candidates: list[dict[str, Any]]) -> list[dict[str, Any]]:
    seen: set[str] = set()
    deduped: list[dict[str, Any]] = []
    for item in candidates:
        text = re.sub(r"\s+", " ", str(item["answer"]).strip())
        key = text.lower()
        if key and key not in seen:
            seen.add(key)
            deduped.append({**item, "answer": text})
    return deduped


def generate_one(
    *,
    tokenizer: Any,
    model: Any,
    prompt: str,
    seed: int,
    max_new_tokens: int,
    temperature: float,
    top_p: float,
) -> str:
    torch.manual_seed(seed)
    if torch.cuda.is_available():
        torch.cuda.manual_seed_all(seed)
    prompt_text = _chat_prompt(tokenizer, prompt)
    inputs = tokenizer(prompt_text, return_tensors="pt")
    inputs = {key: value.to(model.device) for key, value in inputs.items()}
    with torch.no_grad():
        outputs = model.generate(
            **inputs,
            max_new_tokens=max_new_tokens,
            do_sample=True,
            temperature=temperature,
            top_p=top_p,
            top_k=50,
            pad_token_id=tokenizer.eos_token_id,
        )
    generated = outputs[0][inputs["input_ids"].shape[1] :]
    return _strip_thinking(tokenizer.decode(generated, skip_special_tokens=True))


def sample_candidates(
    *,
    rows: list[dict[str, Any]],
    num_samples: int,
    max_new_tokens: int,
    temperature: float,
    top_p: float,
    seed: int,
    reuse: bool,
    include_hard_negatives: bool,
) -> list[dict[str, Any]]:
    if reuse and CANDIDATES_OUT.exists():
        return load_jsonl(CANDIDATES_OUT)

    tokenizer, model = _load_model(base_model_path=BASE_MODEL, adapter_path=SFT_ADAPTER, cpu_only=False)
    output_rows: list[dict[str, Any]] = []
    started = time.perf_counter()
    for row_index, row in enumerate(rows, start=1):
        prompt = str(row["messages"][1]["content"])
        case_candidates: list[dict[str, Any]] = []
        reference = response_text_from_row(row)
        if reference:
            detail = score_answer(row, reference)
            case_candidates.append(
                {
                    "source": "sft_dataset_reference",
                    "sample_index": -1,
                    "answer": reference,
                    "detail": detail,
                    "preference_score": preference_score(row, reference, detail),
                }
            )
        for sample_index in range(num_samples):
            answer = generate_one(
                tokenizer=tokenizer,
                model=model,
                prompt=prompt,
                seed=seed + row_index * 100 + sample_index,
                max_new_tokens=max_new_tokens,
                temperature=temperature,
                top_p=top_p,
            )
            detail = score_answer(row, answer)
            case_candidates.append(
                {
                    "source": "new_sft_sample",
                    "sample_index": sample_index,
                    "answer": answer,
                    "detail": detail,
                    "preference_score": preference_score(row, answer, detail),
                }
            )
        if include_hard_negatives:
            case_candidates.extend(hard_negative_candidates(row))
        case_candidates = sorted(dedupe_candidates(case_candidates), key=lambda item: item["preference_score"], reverse=True)
        output_rows.append(
            {
                "id": row["id"],
                "domain": row["domain"],
                "category": row["category"],
                "query": row.get("query", ""),
                "source_id": row.get("source_id", ""),
                "source_doc_id": row.get("source_doc_id", ""),
                "source_span_ids": row.get("source_span_ids", []),
                "messages": row.get("messages", [])[:2],
                "knowledge_snippets": row.get("knowledge_snippets", []),
                "candidates": case_candidates,
            }
        )
        if row_index % 8 == 0:
            write_jsonl(CANDIDATES_OUT, output_rows)
            elapsed = time.perf_counter() - started
            print(json.dumps({"sampled_rows": row_index, "total_rows": len(rows), "elapsed_seconds": round(elapsed, 1)}))
    write_jsonl(CANDIDATES_OUT, output_rows)
    del model
    del tokenizer
    gc.collect()
    if torch.cuda.is_available():
        torch.cuda.empty_cache()
    return output_rows


def choose_pair(sampled: dict[str, Any], split: str) -> dict[str, Any] | None:
    candidates = sampled["candidates"]
    if len(candidates) < 2:
        return None
    best = candidates[0]
    worst = candidates[-1]
    score_gap = float(best["preference_score"]) - float(worst["preference_score"])
    if score_gap < 12.0:
        return None
    chosen = str(best["answer"]).strip()
    rejected = str(worst["answer"]).strip()
    if chosen.lower() == rejected.lower():
        return None
    primary = str(worst.get("intended_primary_dimension") or infer_primary_dimension(sampled, worst["detail"], rejected, chosen))
    return {
        "id": f"aligned_dpo_v3_{split}_{sampled['domain']}_{sampled['category']}_{sampled['id']}",
        "domain": sampled["domain"],
        "category": sampled["category"],
        "primary_dimension": primary,
        "preference_dimensions": preference_dimensions(primary),
        "reason": pair_reason(primary),
        "messages": sampled["messages"],
        "chosen": {"role": "assistant", "content": chosen},
        "rejected": {"role": "assistant", "content": rejected},
        "source_id": sampled["source_id"],
        "source_sft_id": sampled["id"],
        "source_doc_id": sampled["source_doc_id"],
        "source_span_ids": sampled["source_span_ids"],
        "query": sampled["query"],
        "knowledge_snippets": sampled["knowledge_snippets"],
        "metadata": {
            "source_dataset": "IBM/doc2dial",
            "source_split": "train",
            "dpo_split": split,
            "construction_method": "new_sft_multisample_pairwise_v3",
            "chosen_source": best["source"],
            "rejected_source": worst["source"],
            "chosen_preference_score": round(float(best["preference_score"]), 4),
            "rejected_preference_score": round(float(worst["preference_score"]), 4),
            "score_gap": round(score_gap, 4),
            "chosen_detail": best["detail"],
            "rejected_detail": worst["detail"],
            "allowed_use": ["dpo_training"] if split == "train" else ["dpo_validation"],
            "forbidden_use": ["hidden", "formal_eval"],
        },
    }


def update_dataset_info() -> None:
    info = load_json(DATASET_INFO_PATH)
    template = {
        "ranking": True,
        "formatting": "openai",
        "columns": {"messages": "messages", "chosen": "chosen", "rejected": "rejected"},
        "tags": {
            "role_tag": "role",
            "content_tag": "content",
            "user_tag": "user",
            "assistant_tag": "assistant",
            "system_tag": "system",
        },
    }
    info["aligned_4domain_preference_dpo_train_v3_sft_samples"] = {
        "file_name": "../preference/aligned_4domain_preference_dpo_train_v3_sft_samples.jsonl",
        **template,
    }
    info["aligned_4domain_preference_dpo_val_v3_sft_samples"] = {
        "file_name": "../preference/aligned_4domain_preference_dpo_val_v3_sft_samples.jsonl",
        **template,
    }
    write_json(DATASET_INFO_PATH, info)


def validate_pairs(train_pairs: list[dict[str, Any]], val_pairs: list[dict[str, Any]], sampled: list[dict[str, Any]]) -> dict[str, Any]:
    pairs = train_pairs + val_pairs
    total = max(len(pairs), 1)
    chosen_grounded = sum(1 for row in pairs if row["metadata"]["chosen_detail"]["grounded_correct"]) / total
    rejected_worse = sum(
        1
        for row in pairs
        if row["metadata"]["chosen_preference_score"] > row["metadata"]["rejected_preference_score"]
    ) / total
    return {
        "schema_version": "dpo_v3_sft_sample_pair_validation_v1",
        "sampled_prompt_count": len(sampled),
        "candidate_count": sum(len(row["candidates"]) for row in sampled),
        "train_pair_count": len(train_pairs),
        "validation_pair_count": len(val_pairs),
        "pair_count": len(pairs),
        "sampled_distribution": {
            "by_domain": dict(sorted(Counter(row["domain"] for row in sampled).items())),
            "by_category": dict(sorted(Counter(row["category"] for row in sampled).items())),
            "candidate_by_source": dict(
                sorted(Counter(candidate["source"] for row in sampled for candidate in row["candidates"]).items())
            ),
        },
        "pair_distribution": {
            "by_domain": dict(sorted(Counter(row["domain"] for row in pairs).items())),
            "by_category": dict(sorted(Counter(row["category"] for row in pairs).items())),
            "by_primary_dimension": dict(sorted(Counter(row["primary_dimension"] for row in pairs).items())),
            "by_chosen_source": dict(sorted(Counter(row["metadata"]["chosen_source"] for row in pairs).items())),
            "by_rejected_source": dict(sorted(Counter(row["metadata"]["rejected_source"] for row in pairs).items())),
        },
        "quality": {
            "chosen_grounded_correct_rate": chosen_grounded,
            "chosen_score_gt_rejected_rate": rejected_worse,
            "avg_score_gap": sum(float(row["metadata"]["score_gap"]) for row in pairs) / total,
        },
        "gates": {
            "pair_count_nonzero": len(pairs) > 0,
            "chosen_grounded_correct_rate_min_0_90": chosen_grounded >= 0.90,
            "chosen_score_gt_rejected_rate_1_0": rejected_worse == 1.0,
            "train_val_present": bool(train_pairs) and bool(val_pairs),
        },
    }


def build_report(validation: dict[str, Any], args: argparse.Namespace) -> str:
    quality = validation["quality"]
    dist = validation["pair_distribution"]
    gates = validation["gates"]
    stage_result = "pass" if all(gates.values()) else "fail"
    return f"""# S11 SFT Multi-sample DPO v3 Pair Build

```yaml
stage_id: S11_dpo_v3_sft_sample_pairs
stage_result: {stage_result}
source: new_sft_multisample_candidates
train_pair_count: {validation["train_pair_count"]}
validation_pair_count: {validation["validation_pair_count"]}
```

## 1. What Changed

This dataset is built from multiple `new_sft` sampled answers for the same source-safe SFT prompts. It is closer to an engineering DPO workflow than v2's mostly template-constructed rejected answers.

## 2. Sampling Setup

- train source: `{rel(SFT_TRAIN)}`
- validation source: `{rel(SFT_VAL)}`
- SFT adapter: `{rel(SFT_ADAPTER)}`
- candidates per prompt: `{args.num_samples}` sampled answers plus the SFT dataset reference answer
- controlled hard negatives: `{str(not args.disable_hard_negatives).lower()}`
- temperature: `{args.temperature}`
- top_p: `{args.top_p}`
- max_new_tokens: `{args.max_new_tokens}`
- train prompts per domain/category: `{args.train_per_domain_category}`
- validation prompts per domain/category: `{args.val_per_domain_category}`

## 3. Outputs

- train pairs: `{rel(TRAIN_OUT)}`
- validation pairs: `{rel(VAL_OUT)}`
- sampled candidates: `{rel(CANDIDATES_OUT)}`
- validation report: `{rel(VALIDATION_OUT)}`
- manifest: `{rel(MANIFEST_OUT)}`

## 4. Distribution

- sampled prompts: `{validation["sampled_prompt_count"]}`
- sampled candidates: `{validation["candidate_count"]}`
- candidate by source: `{validation["sampled_distribution"]["candidate_by_source"]}`
- pair by domain: `{dist["by_domain"]}`
- pair by category: `{dist["by_category"]}`
- pair by primary dimension: `{dist["by_primary_dimension"]}`
- chosen source: `{dist["by_chosen_source"]}`
- rejected source: `{dist["by_rejected_source"]}`

## 5. Quality

- chosen_grounded_correct_rate: `{quality["chosen_grounded_correct_rate"]:.6f}`
- chosen_score_gt_rejected_rate: `{quality["chosen_score_gt_rejected_rate"]:.6f}`
- avg_score_gap: `{quality["avg_score_gap"]:.4f}`

## 6. Gates

```yaml
pair_count_nonzero: {str(gates["pair_count_nonzero"]).lower()}
chosen_grounded_correct_rate_min_0_90: {str(gates["chosen_grounded_correct_rate_min_0_90"]).lower()}
chosen_score_gt_rejected_rate_1_0: {str(gates["chosen_score_gt_rejected_rate_1_0"]).lower()}
train_val_present: {str(gates["train_val_present"]).lower()}
```

## 7. Boundary

- This stage builds preference pairs only; it does not prove DPO v3 model quality.
- `new_sft_sample` candidates are natural sampled SFT outputs; `controlled_hard_negative` candidates are labeled fallback negatives used when SFT sampling is too stable.
- Pairs are selected by deterministic scorer/rubric, not full human labeling.
- The next step should be manual spotcheck of selected pairs before training DPO v3.
"""


def main() -> None:
    parser = argparse.ArgumentParser(description="Build DPO v3 pairs from multiple sampled new-SFT answers.")
    parser.add_argument("--train-per-domain-category", type=int, default=6)
    parser.add_argument("--val-per-domain-category", type=int, default=1)
    parser.add_argument("--num-samples", type=int, default=4)
    parser.add_argument("--max-new-tokens", type=int, default=160)
    parser.add_argument("--temperature", type=float, default=0.9)
    parser.add_argument("--top-p", type=float, default=0.95)
    parser.add_argument("--seed", type=int, default=20260617)
    parser.add_argument("--reuse-candidates", action="store_true")
    parser.add_argument("--disable-hard-negatives", action="store_true")
    args = parser.parse_args()

    random.seed(args.seed)
    train_rows = select_rows(load_jsonl(SFT_TRAIN), args.train_per_domain_category)
    val_rows = select_rows(load_jsonl(SFT_VAL), args.val_per_domain_category)
    all_rows = [{**row, "_dpo_split": "train"} for row in train_rows] + [{**row, "_dpo_split": "validation"} for row in val_rows]
    sampled = sample_candidates(
        rows=all_rows,
        num_samples=args.num_samples,
        max_new_tokens=args.max_new_tokens,
        temperature=args.temperature,
        top_p=args.top_p,
        seed=args.seed,
        reuse=args.reuse_candidates,
        include_hard_negatives=not args.disable_hard_negatives,
    )
    pairs_by_split: dict[str, list[dict[str, Any]]] = defaultdict(list)
    split_by_id = {row["id"]: row["_dpo_split"] for row in all_rows}
    for row in sampled:
        split = split_by_id.get(row["id"], "train")
        pair = choose_pair(row, split)
        if pair:
            pairs_by_split[split].append(pair)

    train_pairs = pairs_by_split["train"]
    val_pairs = pairs_by_split["validation"]
    write_jsonl(TRAIN_OUT, train_pairs)
    write_jsonl(VAL_OUT, val_pairs)
    update_dataset_info()
    validation = validate_pairs(train_pairs, val_pairs, sampled)
    manifest = {
        "schema_version": "dpo_v3_sft_sample_manifest_v1",
        "dataset_id": "aligned_4domain_preference_dpo_v3_sft_samples",
        "outputs": {
            "train": rel(TRAIN_OUT),
            "validation": rel(VAL_OUT),
            "candidates": rel(CANDIDATES_OUT),
            "validation_report": rel(VALIDATION_OUT),
            "report": rel(REPORT_OUT),
        },
        "args": vars(args),
        "validation_gates": validation["gates"],
    }
    write_json(VALIDATION_OUT, validation)
    write_json(MANIFEST_OUT, manifest)
    write_text(REPORT_OUT, build_report(validation, args))
    print(json.dumps({"report": rel(REPORT_OUT), "validation": validation, "stage_result": "pass" if all(validation["gates"].values()) else "fail"}, ensure_ascii=False, indent=2))
    if not all(validation["gates"].values()):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
