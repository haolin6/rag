import argparse
import csv
import json
from pathlib import Path
from typing import Any


def load_jsonl(path: Path) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    with path.open("r", encoding="utf-8") as handle:
        for line in handle:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows


def index_by_id(rows: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    indexed: dict[str, dict[str, Any]] = {}
    for row in rows:
        row_id = row["id"]
        if row_id in indexed:
            raise ValueError(f"Duplicate id detected: {row_id}")
        indexed[row_id] = row
    return indexed


def behavior_coverage(expected: list[str], completed: list[str]) -> float:
    if not expected:
        return 1.0
    completed_set = set(completed)
    covered = sum(1 for item in expected if item in completed_set)
    return covered / len(expected)


def should_be_grounded(case: dict[str, Any]) -> bool:
    return case.get("expected_answer_type") == "grounded_response"


def compute_metrics(
    cases: list[dict[str, Any]],
    predictions: dict[str, dict[str, Any]],
) -> tuple[list[dict[str, Any]], dict[str, float]]:
    details: list[dict[str, Any]] = []

    tool_decision_hits = 0
    clarification_hits = 0
    instruction_hits = 0
    grounded_hits = 0
    grounded_total = 0
    final_success_hits = 0
    tool_selection_hits = 0
    tool_selection_total = 0
    coverage_sum = 0.0

    for case in cases:
        row_id = case["id"]
        pred = predictions.get(row_id, {})
        completed_behaviors = pred.get("completed_behaviors", [])
        coverage = behavior_coverage(case.get("expected_behavior", []), completed_behaviors)
        instruction_ok = coverage >= 0.8

        need_tool_ok = pred.get("predicted_need_tool") == case.get("need_tool")
        need_clarification_ok = (
            pred.get("predicted_need_clarification") == case.get("need_clarification")
        )

        tool_name_ok = True
        if case.get("need_tool"):
            tool_selection_total += 1
            tool_name_ok = pred.get("predicted_tool", "") == case.get("expected_tool", "")
            if tool_name_ok:
                tool_selection_hits += 1

        grounded_ok = True
        if should_be_grounded(case):
            grounded_total += 1
            grounded_ok = bool(pred.get("grounded", False))
            if grounded_ok:
                grounded_hits += 1

        final_success_ok = bool(pred.get("final_task_success", False))

        if need_tool_ok:
            tool_decision_hits += 1
        if need_clarification_ok:
            clarification_hits += 1
        if instruction_ok:
            instruction_hits += 1
        if final_success_ok:
            final_success_hits += 1

        coverage_sum += coverage

        details.append(
            {
                "id": row_id,
                "task_type": case.get("task_type", ""),
                "tool_decision_ok": need_tool_ok,
                "clarification_ok": need_clarification_ok,
                "tool_selection_ok": tool_name_ok,
                "instruction_ok": instruction_ok,
                "step_completeness": round(coverage, 4),
                "grounded_ok": grounded_ok,
                "final_task_success": final_success_ok,
            }
        )

    total = len(cases) if cases else 1
    metrics = {
        "case_count": float(len(cases)),
        "instruction_following_accuracy": instruction_hits / total,
        "tool_decision_accuracy": tool_decision_hits / total,
        "clarification_accuracy": clarification_hits / total,
        "step_completeness": coverage_sum / total,
        "grounded_response_rate": grounded_hits / grounded_total if grounded_total else 1.0,
        "tool_selection_accuracy": (
            tool_selection_hits / tool_selection_total if tool_selection_total else 1.0
        ),
        "final_task_success_rate": final_success_hits / total,
    }
    return details, metrics


def write_metrics_csv(path: Path, metrics: dict[str, float]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(["metric", "value"])
        for key, value in metrics.items():
            writer.writerow([key, f"{value:.4f}" if isinstance(value, float) else value])


def write_details_jsonl(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as handle:
        for row in rows:
            handle.write(json.dumps(row, ensure_ascii=False) + "\n")


def main() -> None:
    parser = argparse.ArgumentParser(description="Run the first rule-based dialogue eval.")
    parser.add_argument(
        "--cases",
        default="data/eval/eval_dialogue_v1.jsonl",
        help="Path to the evaluation cases JSONL.",
    )
    parser.add_argument(
        "--predictions",
        required=True,
        help="Path to the model predictions JSONL.",
    )
    parser.add_argument(
        "--metrics-out",
        default="reports/eval_report.csv",
        help="Path to the summary CSV.",
    )
    parser.add_argument(
        "--details-out",
        default="reports/eval_details.jsonl",
        help="Path to the per-case detail JSONL.",
    )
    args = parser.parse_args()

    case_rows = load_jsonl(Path(args.cases))
    prediction_rows = load_jsonl(Path(args.predictions))
    prediction_index = index_by_id(prediction_rows)

    details, metrics = compute_metrics(case_rows, prediction_index)
    write_metrics_csv(Path(args.metrics_out), metrics)
    write_details_jsonl(Path(args.details_out), details)

    print("Evaluation finished.")
    for key, value in metrics.items():
        print(f"{key}: {value:.4f}")


if __name__ == "__main__":
    main()
