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


def derive_expected_action(case: dict[str, Any]) -> str:
    if not case.get("need_tool", False):
        return "no_tool"
    return case.get("expected_tool", "") or "tool_without_name"


def derive_predicted_action(prediction: dict[str, Any]) -> str:
    if not prediction.get("predicted_need_tool", False):
        return "no_tool"
    return prediction.get("predicted_tool", "") or "tool_without_name"


def safe_divide(numerator: float, denominator: float) -> float:
    return numerator / denominator if denominator else 0.0


def compute_metrics(
    cases: list[dict[str, Any]],
    predictions: dict[str, dict[str, Any]],
) -> tuple[list[dict[str, Any]], dict[str, float]]:
    details: list[dict[str, Any]] = []

    case_count = len(cases)
    tool_decision_hits = 0
    clarification_hits = 0
    tool_selection_hits = 0
    tool_selection_total = 0
    action_hits = 0

    unnecessary_tool_calls = 0
    unnecessary_tool_total = 0
    missed_tool_calls = 0
    missed_tool_total = 0
    wrong_tool_calls = 0

    predicted_tool_true = 0
    actual_tool_true = 0
    true_positive_tool = 0

    for case in cases:
        row_id = case["id"]
        pred = predictions.get(row_id, {})

        expected_need_tool = bool(case.get("need_tool", False))
        predicted_need_tool = bool(pred.get("predicted_need_tool", False))
        expected_need_clarification = bool(case.get("need_clarification", False))
        predicted_need_clarification = bool(pred.get("predicted_need_clarification", False))

        tool_ok = predicted_need_tool == expected_need_tool
        clarification_ok = predicted_need_clarification == expected_need_clarification

        expected_action = derive_expected_action(case)
        predicted_action = derive_predicted_action(pred)
        action_ok = predicted_action == expected_action

        if tool_ok:
            tool_decision_hits += 1
        if clarification_ok:
            clarification_hits += 1
        if action_ok:
            action_hits += 1

        if expected_need_tool:
            actual_tool_true += 1
            missed_tool_total += 1
            tool_selection_total += 1
            if predicted_need_tool:
                true_positive_tool += 1
            else:
                missed_tool_calls += 1

            tool_name_ok = pred.get("predicted_tool", "") == case.get("expected_tool", "")
            if tool_name_ok:
                tool_selection_hits += 1
            elif predicted_need_tool:
                wrong_tool_calls += 1
        else:
            unnecessary_tool_total += 1
            tool_name_ok = pred.get("predicted_tool", "") in ("", None)
            if predicted_need_tool:
                unnecessary_tool_calls += 1

        if predicted_need_tool:
            predicted_tool_true += 1

        details.append(
            {
                "id": row_id,
                "task_type": case.get("task_type", ""),
                "expected_action": expected_action,
                "predicted_action": predicted_action,
                "tool_decision_ok": tool_ok,
                "clarification_ok": clarification_ok,
                "tool_selection_ok": tool_name_ok,
                "action_ok": action_ok,
                "notes": pred.get("notes", ""),
            }
        )

    metrics = {
        "case_count": float(case_count),
        "tool_decision_accuracy": safe_divide(tool_decision_hits, case_count),
        "tool_selection_accuracy": safe_divide(tool_selection_hits, tool_selection_total),
        "clarification_accuracy": safe_divide(clarification_hits, case_count),
        "action_accuracy": safe_divide(action_hits, case_count),
        "need_tool_precision": safe_divide(true_positive_tool, predicted_tool_true),
        "need_tool_recall": safe_divide(true_positive_tool, actual_tool_true),
        "unnecessary_tool_call_rate": safe_divide(
            unnecessary_tool_calls, unnecessary_tool_total
        ),
        "missed_tool_call_rate": safe_divide(missed_tool_calls, missed_tool_total),
        "wrong_tool_rate": safe_divide(wrong_tool_calls, tool_selection_total),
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
    parser = argparse.ArgumentParser(description="Run rule-based tool-decision evaluation.")
    parser.add_argument(
        "--cases",
        default="data/eval/tool_decision_eval_v1.jsonl",
        help="Path to the tool-decision evaluation cases JSONL.",
    )
    parser.add_argument(
        "--predictions",
        required=True,
        help="Path to the tool-decision prediction JSONL.",
    )
    parser.add_argument(
        "--metrics-out",
        default="reports/tool_decision_eval_report.csv",
        help="Path to the summary CSV.",
    )
    parser.add_argument(
        "--details-out",
        default="reports/tool_decision_eval_details.jsonl",
        help="Path to the per-case detail JSONL.",
    )
    args = parser.parse_args()

    case_rows = load_jsonl(Path(args.cases))
    prediction_rows = load_jsonl(Path(args.predictions))
    prediction_index = index_by_id(prediction_rows)

    details, metrics = compute_metrics(case_rows, prediction_index)
    write_metrics_csv(Path(args.metrics_out), metrics)
    write_details_jsonl(Path(args.details_out), details)

    print("Tool-decision evaluation finished.")
    for key, value in metrics.items():
        print(f"{key}: {value:.4f}")


if __name__ == "__main__":
    main()
