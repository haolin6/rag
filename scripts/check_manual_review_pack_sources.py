"""Check that manual-review pack rows still match source cases and predictions."""

from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path
from typing import Any


CASE_COLUMNS = [
    "query",
    "expected_domain",
    "expected_need_clarification",
    "expected_final_task_success",
    "expected_source_substrings",
]
PREDICTION_COLUMNS = [
    "predicted_domain",
    "predicted_confidence",
    "predicted_needs_clarification",
    "predicted_final_task_success",
    "used_tool",
    "citation_count",
    "citations",
    "answer",
]


def _read_csv(path: Path) -> list[dict[str, str]]:
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def _read_jsonl_by_id(path: Path) -> dict[str, dict[str, Any]]:
    records: dict[str, dict[str, Any]] = {}
    with path.open("r", encoding="utf-8") as handle:
        for line_number, line in enumerate(handle, start=1):
            stripped = line.strip()
            if not stripped:
                continue
            record = json.loads(stripped)
            record_id = record.get("id")
            if not record_id:
                raise ValueError(f"missing id at {path}:{line_number}")
            records[str(record_id)] = record
    return records


def _expected_sources(case: dict[str, Any]) -> str:
    values = case.get("expected_source_substrings", [])
    if not isinstance(values, list):
        return ""
    return "; ".join(str(value) for value in values)


def _citation_summary(citations: Any) -> str:
    if not isinstance(citations, list):
        return ""
    parts: list[str] = []
    for citation in citations:
        if not isinstance(citation, dict):
            continue
        chunk_id = citation.get("chunk_id", "")
        source = citation.get("source", "")
        title = citation.get("title", "")
        parts.append(" | ".join(str(value) for value in (chunk_id, title, source) if value))
    return "; ".join(parts)


def _as_cell(value: Any) -> str:
    return str(value)


def _expected_case_values(case: dict[str, Any]) -> dict[str, str]:
    return {
        "query": _as_cell(case.get("query", "")),
        "expected_domain": _as_cell(case.get("expected_domain", "")),
        "expected_need_clarification": _as_cell(case.get("expected_need_clarification", "")),
        "expected_final_task_success": _as_cell(case.get("expected_final_task_success", "")),
        "expected_source_substrings": _expected_sources(case),
    }


def _expected_prediction_values(prediction: dict[str, Any]) -> dict[str, str]:
    citations = prediction.get("citations", [])
    return {
        "predicted_domain": _as_cell(prediction.get("predicted_domain", "")),
        "predicted_confidence": _as_cell(prediction.get("predicted_confidence", "")),
        "predicted_needs_clarification": _as_cell(prediction.get("needs_clarification", "")),
        "predicted_final_task_success": _as_cell(prediction.get("final_task_success", "")),
        "used_tool": _as_cell(prediction.get("used_tool", "")),
        "citation_count": _as_cell(len(citations) if isinstance(citations, list) else ""),
        "citations": _citation_summary(citations),
        "answer": _as_cell(prediction.get("answer", "")),
    }


def check(input_csv: Path) -> dict[str, Any]:
    rows = _read_csv(input_csv)
    case_cache: dict[str, dict[str, dict[str, Any]]] = {}
    prediction_cache: dict[str, dict[str, dict[str, Any]]] = {}
    errors: list[str] = []
    mismatches: list[dict[str, str]] = []

    for row in rows:
        case_id = row.get("case_id", "")
        case_file = row.get("source_case_file", "")
        prediction_file = row.get("source_prediction_file", "")

        if case_file not in case_cache:
            case_cache[case_file] = _read_jsonl_by_id(Path(case_file))
        if prediction_file not in prediction_cache:
            prediction_cache[prediction_file] = _read_jsonl_by_id(Path(prediction_file))

        case = case_cache[case_file].get(case_id)
        prediction = prediction_cache[prediction_file].get(case_id)
        if case is None:
            errors.append(f"missing source case: {case_id} in {case_file}")
            continue
        if prediction is None:
            errors.append(f"missing source prediction: {case_id} in {prediction_file}")
            prediction = {}

        expected_values = {
            **_expected_case_values(case),
            **_expected_prediction_values(prediction),
        }
        for column in [*CASE_COLUMNS, *PREDICTION_COLUMNS]:
            expected = expected_values[column]
            actual = row.get(column, "")
            if actual != expected:
                mismatches.append(
                    {
                        "case_id": case_id,
                        "column": column,
                        "expected": expected,
                        "actual": actual,
                    }
                )

    return {
        "input_csv": str(input_csv),
        "rows": len(rows),
        "source_case_files": sorted(case_cache),
        "source_prediction_files": sorted(prediction_cache),
        "checked_columns": [*CASE_COLUMNS, *PREDICTION_COLUMNS],
        "mismatch_count": len(mismatches),
        "mismatches": mismatches[:20],
        "errors": errors,
        "status": "PASS" if not errors and not mismatches else "FAIL",
    }


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input-csv", required=True)
    parser.add_argument("--json-out", default="")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    payload = check(Path(args.input_csv))
    if args.json_out:
        output = Path(args.json_out)
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"status: {payload['status']}")
    print(f"rows: {payload['rows']}")
    print(f"mismatch_count: {payload['mismatch_count']}")
    if payload["errors"]:
        print("errors:")
        for error in payload["errors"]:
            print(f"- {error}")
    if payload["status"] != "PASS":
        raise SystemExit(1)


if __name__ == "__main__":
    main()
