from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path
from typing import Any


def load_jsonl(path: Path) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    with path.open("r", encoding="utf-8") as handle:
        for line in handle:
            cleaned = line.strip()
            if cleaned:
                rows.append(json.loads(cleaned))
    return rows


def index_by_id(rows: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    indexed: dict[str, dict[str, Any]] = {}
    for row in rows:
        row_id = str(row["id"])
        if row_id in indexed:
            raise ValueError(f"Duplicate id detected: {row_id}")
        indexed[row_id] = row
    return indexed


def _citation_support_ok(expected_sources: list[str], actual_citations: list[dict[str, Any]]) -> bool:
    if not expected_sources:
        return True
    if not actual_citations:
        return False
    serialized = " ".join(
        f"{item.get('title', '')} {item.get('source', '')} {item.get('snippet', '')}"
        for item in actual_citations
    ).lower()
    return all(source.lower() in serialized for source in expected_sources)


def compute_metrics(
    cases: list[dict[str, Any]],
    predictions: list[dict[str, Any]] | dict[str, dict[str, Any]],
) -> tuple[list[dict[str, Any]], dict[str, float]]:
    prediction_index = predictions if isinstance(predictions, dict) else index_by_id(predictions)

    details: list[dict[str, Any]] = []
    domain_hits = 0
    grounded_hits = 0
    citation_hits = 0
    clarification_hits = 0
    success_hits = 0

    for case in cases:
        pred = prediction_index.get(str(case["id"]), {})
        predicted_domain = str(pred.get("predicted_domain", "") or "")
        citations = list(pred.get("citations", []) or [])
        needs_clarification = bool(pred.get("needs_clarification", False))
        final_task_success = bool(pred.get("final_task_success", False))

        expected_domain = str(case.get("expected_domain", "") or "")
        expected_need_clarification = bool(case.get("expected_need_clarification", False))
        expected_sources = list(case.get("expected_source_substrings", []) or [])

        domain_ok = predicted_domain == expected_domain
        grounded_ok = bool(citations) if not expected_need_clarification else True
        citation_ok = _citation_support_ok(expected_sources, citations)
        clarification_ok = needs_clarification == expected_need_clarification
        success_ok = final_task_success == bool(case.get("expected_final_task_success", False))

        if domain_ok:
            domain_hits += 1
        if grounded_ok:
            grounded_hits += 1
        if citation_ok:
            citation_hits += 1
        if clarification_ok:
            clarification_hits += 1
        if success_ok:
            success_hits += 1

        details.append(
            {
                "id": case["id"],
                "expected_domain": expected_domain,
                "predicted_domain": predicted_domain,
                "domain_ok": domain_ok,
                "grounded_ok": grounded_ok,
                "citation_ok": citation_ok,
                "clarification_ok": clarification_ok,
                "success_ok": success_ok,
                "used_tool": pred.get("used_tool", ""),
            }
        )

    total = len(cases) if cases else 1
    metrics = {
        "case_count": float(len(cases)),
        "domain_accuracy": domain_hits / total,
        "grounded_answer_rate": grounded_hits / total,
        "citation_support_rate": citation_hits / total,
        "clarification_accuracy": clarification_hits / total,
        "final_task_success_rate": success_hits / total,
    }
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
    parser = argparse.ArgumentParser(description="Evaluate end-to-end routed-agent predictions.")
    parser.add_argument(
        "--cases",
        default="data/eval/agent_dialogue_eval_v1.jsonl",
        help="Path to agent dialogue eval cases JSONL.",
    )
    parser.add_argument(
        "--predictions",
        required=True,
        help="Path to agent prediction JSONL.",
    )
    parser.add_argument(
        "--metrics-out",
        default="reports/agent_dialogue_eval_v1_report.csv",
        help="Path to summary CSV.",
    )
    parser.add_argument(
        "--details-out",
        default="reports/agent_dialogue_eval_v1_details.jsonl",
        help="Path to per-case details JSONL.",
    )
    args = parser.parse_args()

    case_rows = load_jsonl(Path(args.cases))
    prediction_rows = load_jsonl(Path(args.predictions))
    details, metrics = compute_metrics(case_rows, prediction_rows)
    write_metrics_csv(Path(args.metrics_out), metrics)
    write_details_jsonl(Path(args.details_out), details)

    print("Agent dialogue evaluation finished.")
    for key, value in metrics.items():
        print(f"{key}: {value:.4f}")


if __name__ == "__main__":
    main()
