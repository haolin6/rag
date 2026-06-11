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


def compute_metrics(
    cases: list[dict[str, Any]],
    predictions: list[dict[str, Any]] | dict[str, dict[str, Any]],
    confidence_threshold: float = 0.58,
) -> tuple[list[dict[str, Any]], dict[str, float]]:
    prediction_index = predictions if isinstance(predictions, dict) else index_by_id(predictions)

    details: list[dict[str, Any]] = []
    routed_case_total = 0
    routed_case_hits = 0
    top2_hits = 0
    abstain_total = 0
    abstain_hits = 0
    cross_domain_errors = 0

    for case in cases:
        pred = prediction_index.get(str(case["id"]), {})
        expected_domain = str(case.get("expected_domain", "") or "")
        should_abstain = bool(case.get("should_abstain", False))
        predicted_domain = str(pred.get("predicted_domain", "") or "")
        predicted_confidence = float(pred.get("predicted_confidence", 0.0) or 0.0)
        predicted_top2 = tuple(pred.get("predicted_top2_domains", []) or [])

        if should_abstain:
            abstain_total += 1
            abstain_ok = predicted_confidence < confidence_threshold or predicted_domain == ""
            if abstain_ok:
                abstain_hits += 1
            domain_ok = abstain_ok
        else:
            routed_case_total += 1
            domain_ok = predicted_domain == expected_domain
            top2_ok = expected_domain in predicted_top2
            if domain_ok:
                routed_case_hits += 1
            if top2_ok:
                top2_hits += 1
            if predicted_domain and predicted_domain != expected_domain:
                cross_domain_errors += 1

        details.append(
            {
                "id": case["id"],
                "expected_domain": expected_domain,
                "predicted_domain": predicted_domain,
                "predicted_confidence": round(predicted_confidence, 4),
                "predicted_top2_domains": list(predicted_top2),
                "should_abstain": should_abstain,
                "domain_ok": domain_ok,
                "reason": pred.get("reason", ""),
            }
        )

    metrics = {
        "case_count": float(len(cases)),
        "domain_accuracy": routed_case_hits / routed_case_total if routed_case_total else 1.0,
        "top2_recall": top2_hits / routed_case_total if routed_case_total else 1.0,
        "low_confidence_abstain_rate": abstain_hits / abstain_total if abstain_total else 1.0,
        "cross_domain_misroute_rate": cross_domain_errors / routed_case_total if routed_case_total else 0.0,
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
    parser = argparse.ArgumentParser(description="Evaluate domain-router predictions.")
    parser.add_argument(
        "--cases",
        default="data/eval/domain_router_eval_v1.jsonl",
        help="Path to router eval cases JSONL.",
    )
    parser.add_argument(
        "--predictions",
        required=True,
        help="Path to router prediction JSONL.",
    )
    parser.add_argument(
        "--metrics-out",
        default="reports/domain_router_eval_v1_report.csv",
        help="Path to summary CSV.",
    )
    parser.add_argument(
        "--details-out",
        default="reports/domain_router_eval_v1_details.jsonl",
        help="Path to per-case details JSONL.",
    )
    parser.add_argument(
        "--confidence-threshold",
        type=float,
        default=0.58,
        help="Threshold below which fallback is considered correct for abstain cases.",
    )
    args = parser.parse_args()

    case_rows = load_jsonl(Path(args.cases))
    prediction_rows = load_jsonl(Path(args.predictions))
    details, metrics = compute_metrics(
        case_rows,
        prediction_rows,
        confidence_threshold=args.confidence_threshold,
    )
    write_metrics_csv(Path(args.metrics_out), metrics)
    write_details_jsonl(Path(args.details_out), details)

    print("Domain-router evaluation finished.")
    for key, value in metrics.items():
        print(f"{key}: {value:.4f}")


if __name__ == "__main__":
    main()
