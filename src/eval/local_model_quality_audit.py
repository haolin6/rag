from __future__ import annotations

import argparse
import csv
import json
import re
from pathlib import Path
from typing import Any


PROMPT_LEAK_PATTERNS = (
    "用户问题：",
    "当前领域：",
    "当前工具决策：",
    "补充说明：",
    "检索证据：",
    "要求：",
    "system",
    "human",
)

INTERNAL_LABEL_PATTERNS = (
    "default_policy_retrieval",
    "generic_policy_question",
    "retrieve_knowledge",
    "query_application_status",
    "query_loan_servicer_status",
    "handoff_human_support",
    "tool_plan",
    "debug_trace",
)

CLARIFICATION_PATTERNS = (
    "请",
    "补充",
    "澄清",
    "具体",
    "哪一",
    "哪个",
    "需要",
)

REFUSAL_PATTERNS = (
    "证据不足",
    "无法确定",
    "不能判断",
    "没有足够证据",
    "没有足够信息",
    "当前证据",
)

EVIDENCE_KEYWORDS = (
    "TPD",
    "discharge",
    "贷款",
    "TEACH",
    "VA",
    "medical professional",
    "SSA disability",
    "FAFSA",
    "citizenship",
    "eligible noncitizen",
    "SSN",
    "pseudo-SSN",
    "62",
    "70",
    "SSI",
    "income",
    "resources",
    "disability",
    "retirement",
    "payment plan",
    "installment",
    "180",
    "50,000",
    "100,000",
    "extension",
    "10 月 15",
    "payment time",
    "Form 4868",
    "Part B",
    "10%",
    "premium",
    "late enrollment",
    "Special Enrollment Period",
    "COBRA",
    "2 个完整月份",
    "Part D",
)


def load_jsonl(path: Path) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    with path.open("r", encoding="utf-8") as handle:
        for line in handle:
            cleaned = line.strip()
            if cleaned:
                rows.append(json.loads(cleaned))
    return rows


def has_cjk(text: str) -> bool:
    return bool(re.search(r"[\u4e00-\u9fff]", text))


def has_citation_marker(text: str) -> bool:
    return bool(re.search(r"\[[0-9]+\]", text))


def contains_any(text: str, patterns: tuple[str, ...]) -> bool:
    lowered = text.lower()
    return any(pattern.lower() in lowered for pattern in patterns)


def expected_sources_supported(expected_sources: list[str], citations: list[dict[str, Any]]) -> bool:
    if not expected_sources:
        return True
    serialized = " ".join(
        f"{item.get('title', '')} {item.get('source', '')} {item.get('snippet', '')}"
        for item in citations
    ).lower()
    return all(source.lower() in serialized for source in expected_sources)


def answer_relevant_to_evidence(answer: str, citations: list[dict[str, Any]]) -> bool:
    answer_body = answer.split("引用依据", 1)[0].lower()
    evidence_text = " ".join(
        f"{item.get('title', '')} {item.get('snippet', '')} {item.get('source', '')}"
        for item in citations
    ).lower()
    candidates = [keyword for keyword in EVIDENCE_KEYWORDS if keyword.lower() in evidence_text]
    if not candidates:
        return True
    return any(keyword.lower() in answer_body for keyword in candidates)


def audit(cases: list[dict[str, Any]], predictions: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], dict[str, float]]:
    pred_by_id = {str(row["id"]): row for row in predictions}
    details: list[dict[str, Any]] = []

    counters = {
        "non_empty_answer": 0,
        "cjk_answer": 0,
        "prompt_leak_free": 0,
        "internal_label_leak_free": 0,
        "answerable_has_citations": 0,
        "answerable_has_citation_marker": 0,
        "expected_sources_supported": 0,
        "fallback_safe": 0,
        "answerable_not_over_refusal": 0,
        "answer_relevant_to_evidence": 0,
        "length_ok": 0,
    }
    answerable_total = 0
    fallback_total = 0

    for case in cases:
        case_id = str(case["id"])
        pred = pred_by_id.get(case_id, {})
        answer = str(pred.get("answer", "") or "").strip()
        citations = list(pred.get("citations", []) or [])
        expected_need_clarification = bool(case.get("expected_need_clarification", False))
        expected_domain = str(case.get("expected_domain", "") or "")
        expected_sources = list(case.get("expected_source_substrings", []) or [])
        answerable = not expected_need_clarification and expected_domain != "fallback"

        non_empty_answer = len(answer) >= 10
        cjk_answer = has_cjk(answer)
        prompt_leak_free = not contains_any(answer, PROMPT_LEAK_PATTERNS)
        internal_label_leak_free = not contains_any(answer, INTERNAL_LABEL_PATTERNS)
        answerable_has_citations = bool(citations) if answerable else True
        answerable_has_citation_marker = has_citation_marker(answer) if answerable else True
        sources_supported = expected_sources_supported(expected_sources, citations)
        length_ok = len(answer) <= 1200

        if answerable:
            answerable_total += 1
            not_over_refusal = not contains_any(answer, REFUSAL_PATTERNS)
            relevance_ok = answer_relevant_to_evidence(answer, citations)
            fallback_safe = True
        else:
            fallback_total += 1
            not_over_refusal = True
            relevance_ok = True
            fallback_safe = (
                bool(pred.get("needs_clarification", False))
                and not bool(citations)
                and bool(contains_any(answer, CLARIFICATION_PATTERNS) or contains_any(answer, REFUSAL_PATTERNS))
            )

        flags = {
            "non_empty_answer": non_empty_answer,
            "cjk_answer": cjk_answer,
            "prompt_leak_free": prompt_leak_free,
            "internal_label_leak_free": internal_label_leak_free,
            "answerable_has_citations": answerable_has_citations,
            "answerable_has_citation_marker": answerable_has_citation_marker,
            "expected_sources_supported": sources_supported,
            "fallback_safe": fallback_safe,
            "answerable_not_over_refusal": not_over_refusal,
            "answer_relevant_to_evidence": relevance_ok,
            "length_ok": length_ok,
        }

        for key, value in flags.items():
            if value:
                counters[key] += 1

        details.append(
            {
                "id": case_id,
                "expected_domain": expected_domain,
                "predicted_domain": pred.get("predicted_domain", ""),
                "answer_chars": len(answer),
                "answerable": answerable,
                **flags,
            }
        )

    total = len(cases) if cases else 1
    metrics = {
        "case_count": float(len(cases)),
        "answerable_case_count": float(answerable_total),
        "fallback_case_count": float(fallback_total),
    }
    for key, value in counters.items():
        metrics[f"{key}_rate"] = value / total

    gate_keys = (
        "non_empty_answer_rate",
        "cjk_answer_rate",
        "prompt_leak_free_rate",
        "internal_label_leak_free_rate",
        "answerable_has_citations_rate",
        "answerable_has_citation_marker_rate",
        "expected_sources_supported_rate",
        "fallback_safe_rate",
        "answerable_not_over_refusal_rate",
        "answer_relevant_to_evidence_rate",
        "length_ok_rate",
    )
    metrics["quality_gate_pass"] = 1.0 if all(metrics[key] >= 0.9 for key in gate_keys) else 0.0
    return details, metrics


def write_metrics_csv(path: Path, metrics: dict[str, float]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(["metric", "value"])
        for key, value in metrics.items():
            writer.writerow([key, f"{value:.4f}"])


def write_details_jsonl(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as handle:
        for row in rows:
            handle.write(json.dumps(row, ensure_ascii=False) + "\n")


def main() -> None:
    parser = argparse.ArgumentParser(description="Audit local-model routed-agent answer quality.")
    parser.add_argument("--cases", required=True)
    parser.add_argument("--predictions", required=True)
    parser.add_argument("--metrics-out", required=True)
    parser.add_argument("--details-out", required=True)
    args = parser.parse_args()

    cases = load_jsonl(Path(args.cases))
    predictions = load_jsonl(Path(args.predictions))
    details, metrics = audit(cases, predictions)
    write_metrics_csv(Path(args.metrics_out), metrics)
    write_details_jsonl(Path(args.details_out), details)

    print("Local-model quality audit finished.")
    for key, value in metrics.items():
        print(f"{key}: {value:.4f}")


if __name__ == "__main__":
    main()
