"""Validate manual quality-review CSV labels and produce an audit report."""

from __future__ import annotations

import argparse
import csv
import json
from datetime import date
from pathlib import Path
from typing import Any


SCORE_COLUMNS = {
    "groundedness": "reviewer_groundedness_score_0_2",
    "citation_support": "reviewer_citation_support_score_0_2",
    "clarification_or_refusal": "reviewer_clarification_or_refusal_score_0_2",
    "domain_routing": "reviewer_domain_routing_score_0_2",
}
OVERALL_COLUMN = "reviewer_overall_pass_yes_no"
PROVENANCE_COLUMN = "reviewer_provenance"
NOTES_COLUMN = "reviewer_notes"
IDENTITY_COLUMNS = ["case_id", "query", "answer"]
REQUIRED_COLUMNS = IDENTITY_COLUMNS + list(SCORE_COLUMNS.values()) + [OVERALL_COLUMN, PROVENANCE_COLUMN, NOTES_COLUMN]
YES_VALUES = {"yes", "y", "true", "1", "pass"}
NO_VALUES = {"no", "n", "false", "0", "fail"}


def _read_csv(path: Path) -> tuple[list[str], list[dict[str, str]]]:
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        return list(reader.fieldnames or []), list(reader)


def _parse_score(value: str) -> int | None:
    stripped = str(value).strip()
    if not stripped:
        return None
    try:
        score = int(stripped)
    except ValueError:
        return None
    if score not in {0, 1, 2}:
        return None
    return score


def _parse_overall(value: str) -> bool | None:
    normalized = str(value).strip().lower()
    if not normalized:
        return None
    if normalized in YES_VALUES:
        return True
    if normalized in NO_VALUES:
        return False
    return None


def _validate_row(row: dict[str, str], row_number: int) -> dict[str, Any]:
    missing_fields: list[str] = []
    invalid_fields: list[str] = []
    warnings: list[str] = []

    case_id = row.get("case_id", "").strip()
    if not case_id:
        missing_fields.append("case_id")

    parsed_scores: dict[str, int | None] = {}
    for dimension, column in SCORE_COLUMNS.items():
        raw_value = row.get(column, "")
        parsed = _parse_score(raw_value)
        parsed_scores[dimension] = parsed
        if not str(raw_value).strip():
            missing_fields.append(column)
        elif parsed is None:
            invalid_fields.append(column)

    raw_overall = row.get(OVERALL_COLUMN, "")
    parsed_overall = _parse_overall(raw_overall)
    if not str(raw_overall).strip():
        missing_fields.append(OVERALL_COLUMN)
    elif parsed_overall is None:
        invalid_fields.append(OVERALL_COLUMN)

    provenance = row.get(PROVENANCE_COLUMN, "").strip()
    if not provenance:
        missing_fields.append(PROVENANCE_COLUMN)

    notes = row.get(NOTES_COLUMN, "").strip()
    has_non_perfect_score = any(score is not None and score < 2 for score in parsed_scores.values())
    if has_non_perfect_score and not notes:
        warnings.append("non_perfect_score_without_notes")

    fully_valid = not missing_fields and not invalid_fields
    return {
        "row_number": row_number,
        "case_id": case_id,
        "fully_valid": fully_valid,
        "missing_fields": missing_fields,
        "invalid_fields": invalid_fields,
        "warnings": warnings,
    }


def validate(fieldnames: list[str], rows: list[dict[str, str]]) -> dict[str, Any]:
    missing_columns = [column for column in REQUIRED_COLUMNS if column not in fieldnames]
    row_results = [_validate_row(row, index) for index, row in enumerate(rows, start=2)]
    rows_with_missing_values = [item for item in row_results if item["missing_fields"]]
    rows_with_invalid_values = [item for item in row_results if item["invalid_fields"]]
    rows_with_warnings = [item for item in row_results if item["warnings"]]
    fully_valid_rows = [item for item in row_results if item["fully_valid"]]
    rows_with_any_review_value = [
        item
        for item, row in zip(row_results, rows, strict=True)
        if any(str(row.get(column, "")).strip() for column in list(SCORE_COLUMNS.values()) + [OVERALL_COLUMN])
    ]

    if missing_columns:
        status = "invalid_csv_shape"
    elif not rows_with_any_review_value:
        status = "incomplete_no_review_values"
    elif rows_with_invalid_values:
        status = "invalid_review_values"
    elif len(fully_valid_rows) < len(rows):
        status = "incomplete_review_values"
    else:
        status = "complete_valid_review_values"

    return {
        "generated_date": date.today().isoformat(),
        "status": status,
        "total_rows": len(rows),
        "missing_columns": missing_columns,
        "fully_valid_rows": len(fully_valid_rows),
        "rows_with_provenance": sum(1 for row in rows if row.get(PROVENANCE_COLUMN, "").strip()),
        "rows_with_any_review_value": len(rows_with_any_review_value),
        "rows_with_missing_values": len(rows_with_missing_values),
        "rows_with_invalid_values": len(rows_with_invalid_values),
        "rows_with_warnings": len(rows_with_warnings),
        "row_results": row_results,
    }


def _write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def _format_list(values: list[str]) -> str:
    if not values:
        return "n/a"
    return ", ".join(f"`{value}`" for value in values)


def _write_markdown(path: Path, payload: dict[str, Any], input_csv: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    lines = [
        "# Manual Review Validation v1",
        "",
        f"Generated date: {payload['generated_date']}",
        f"Input CSV: `{input_csv}`",
        f"Status: `{payload['status']}`",
        "",
        "## Summary",
        "",
        "| Metric | Value |",
        "| --- | --- |",
        f"| `total_rows` | `{payload['total_rows']}` |",
        f"| `fully_valid_rows` | `{payload['fully_valid_rows']}` |",
        f"| `rows_with_provenance` | `{payload['rows_with_provenance']}` |",
        f"| `rows_with_any_review_value` | `{payload['rows_with_any_review_value']}` |",
        f"| `rows_with_missing_values` | `{payload['rows_with_missing_values']}` |",
        f"| `rows_with_invalid_values` | `{payload['rows_with_invalid_values']}` |",
        f"| `rows_with_warnings` | `{payload['rows_with_warnings']}` |",
        f"| `missing_columns` | {_format_list(payload['missing_columns'])} |",
        "",
        "## Row Checks",
        "",
        "| Row | Case ID | Fully Valid | Missing Fields | Invalid Fields | Warnings |",
        "| --- | --- | --- | --- | --- | --- |",
    ]
    for item in payload["row_results"]:
        lines.append(
            "| `{row}` | `{case_id}` | `{valid}` | {missing} | {invalid} | {warnings} |".format(
                row=item["row_number"],
                case_id=item["case_id"] or "n/a",
                valid=item["fully_valid"],
                missing=_format_list(item["missing_fields"]),
                invalid=_format_list(item["invalid_fields"]),
                warnings=_format_list(item["warnings"]),
            )
        )

    lines.extend(
        [
            "",
            "## How To Interpret",
            "",
            "- `incomplete_no_review_values`: the review sheet is structurally valid, but no human labels have been filled.",
            "- `incomplete_review_values`: some labels exist, but at least one required reviewer field is missing.",
            "- `invalid_review_values`: at least one label is outside the accepted values.",
            "- `complete_valid_review_values`: every row has valid reviewer scores and overall labels.",
            "",
            "## Claim Boundary",
            "",
            "- This validation report checks label completeness and format only.",
            "- It does not judge whether the human labels themselves are correct.",
            "- A complete validation report must still be paired with the summary pass rates before claiming completed quality review.",
            "- Do not claim independent human expert review unless reviewer provenance confirms a human reviewer filled or approved the labels.",
        ]
    )
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input-csv", required=True)
    parser.add_argument("--report-out", required=True)
    parser.add_argument("--json-out", required=True)
    parser.add_argument("--fail-on-invalid-shape", action="store_true")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    input_csv = Path(args.input_csv)
    fieldnames, rows = _read_csv(input_csv)
    payload = validate(fieldnames, rows)
    _write_json(Path(args.json_out), payload)
    _write_markdown(Path(args.report_out), payload, input_csv)
    print(f"status: {payload['status']}")
    print(f"fully_valid_rows: {payload['fully_valid_rows']}")
    print(f"rows_with_invalid_values: {payload['rows_with_invalid_values']}")
    print(f"wrote markdown report to {args.report_out}")
    print(f"wrote json report to {args.json_out}")
    if args.fail_on_invalid_shape and payload["status"] == "invalid_csv_shape":
        raise SystemExit(2)


if __name__ == "__main__":
    main()
