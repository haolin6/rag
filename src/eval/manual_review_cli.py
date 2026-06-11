"""Assist human reviewers in filling manual quality-review CSV labels.

This module does not infer or generate review labels. It only displays cases,
validates reviewer-provided labels, and writes them to the review CSV when
explicitly requested.
"""

from __future__ import annotations

import argparse
import csv
import sys
from pathlib import Path
from typing import Any


DEFAULT_INPUT = Path("reports/manual_quality_review_sample10_v1.csv")
SCORE_COLUMNS = {
    "groundedness": "reviewer_groundedness_score_0_2",
    "citation_support": "reviewer_citation_support_score_0_2",
    "clarification_or_refusal": "reviewer_clarification_or_refusal_score_0_2",
    "domain_routing": "reviewer_domain_routing_score_0_2",
}
OVERALL_COLUMN = "reviewer_overall_pass_yes_no"
PROVENANCE_COLUMN = "reviewer_provenance"
NOTES_COLUMN = "reviewer_notes"
REVIEW_COLUMNS = list(SCORE_COLUMNS.values()) + [OVERALL_COLUMN, PROVENANCE_COLUMN, NOTES_COLUMN]
DEFAULT_PROVENANCE = "manual_reviewer_unspecified"


def _read_csv(path: Path) -> tuple[list[str], list[dict[str, str]]]:
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        return list(reader.fieldnames or []), list(reader)


def _write_csv(path: Path, fieldnames: list[str], rows: list[dict[str, str]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if PROVENANCE_COLUMN not in fieldnames:
        insert_at = fieldnames.index(NOTES_COLUMN) if NOTES_COLUMN in fieldnames else len(fieldnames)
        fieldnames = fieldnames[:insert_at] + [PROVENANCE_COLUMN] + fieldnames[insert_at:]
    for row in rows:
        row.setdefault(PROVENANCE_COLUMN, "")
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def _review_status(row: dict[str, str]) -> str:
    values = [str(row.get(column, "")).strip() for column in REVIEW_COLUMNS[:-1]]
    if all(values):
        return "filled"
    if any(values):
        return "partial"
    return "not_filled"


def _find_row(rows: list[dict[str, str]], case_id: str) -> dict[str, str] | None:
    for row in rows:
        if row.get("case_id") == case_id:
            return row
    return None


def _format_boolish(value: str) -> str:
    stripped = str(value).strip()
    return stripped if stripped else "n/a"


def list_cases(rows: list[dict[str, str]]) -> None:
    print("case_id,status,expected_domain,predicted_domain,expected_clarification,predicted_clarification")
    for row in rows:
        print(
            ",".join(
                [
                    row.get("case_id", ""),
                    _review_status(row),
                    row.get("expected_domain", ""),
                    row.get("predicted_domain", ""),
                    _format_boolish(row.get("expected_need_clarification", "")),
                    _format_boolish(row.get("predicted_needs_clarification", "")),
                ]
            )
        )


def show_case(row: dict[str, str]) -> None:
    print(f"Case ID: {row.get('case_id', '')}")
    print(f"Review status: {_review_status(row)}")
    print(f"Reason: {row.get('review_subset_reason', '')}")
    print(f"Expected domain: {row.get('expected_domain', '')}")
    print(f"Predicted domain: {row.get('predicted_domain', '')}")
    print(f"Predicted confidence: {row.get('predicted_confidence', '')}")
    print(f"Expected needs clarification: {row.get('expected_need_clarification', '')}")
    print(f"Predicted needs clarification: {row.get('predicted_needs_clarification', '')}")
    print(f"Expected final task success: {row.get('expected_final_task_success', '')}")
    print(f"Predicted final task success: {row.get('predicted_final_task_success', '')}")
    print("")
    print("Query:")
    print(row.get("query", ""))
    print("")
    print("Answer:")
    print(row.get("answer", ""))
    print("")
    print("Citations:")
    citations = row.get("citations", "").strip()
    print(citations if citations else "n/a")
    print("")
    print("Expected source substrings:")
    expected_sources = row.get("expected_source_substrings", "").strip()
    print(expected_sources if expected_sources else "n/a")
    print("")
    print("Current reviewer fields:")
    for column in REVIEW_COLUMNS:
        print(f"- {column}: {row.get(column, '')}")


def _validate_score(value: int | None, label: str) -> int:
    if value is None:
        raise ValueError(f"{label} score is required when updating a case.")
    if value not in {0, 1, 2}:
        raise ValueError(f"{label} score must be one of 0, 1, 2.")
    return value


def _validate_overall(value: str | None) -> str:
    if value is None or not value.strip():
        raise ValueError("overall label is required when updating a case.")
    normalized = value.strip().lower()
    if normalized not in {"yes", "no"}:
        raise ValueError("overall label must be 'yes' or 'no'.")
    return normalized


def update_case(row: dict[str, str], args: argparse.Namespace) -> None:
    scores = {
        "groundedness": _validate_score(args.groundedness, "groundedness"),
        "citation_support": _validate_score(args.citation_support, "citation_support"),
        "clarification_or_refusal": _validate_score(
            args.clarification_or_refusal,
            "clarification_or_refusal",
        ),
        "domain_routing": _validate_score(args.domain_routing, "domain_routing"),
    }
    overall = _validate_overall(args.overall)
    provenance = (args.provenance or row.get(PROVENANCE_COLUMN) or DEFAULT_PROVENANCE).strip()
    notes = (args.notes or "").strip()
    if any(score < 2 for score in scores.values()) and not notes:
        raise ValueError("notes are required when any score is lower than 2.")

    for dimension, score in scores.items():
        row[SCORE_COLUMNS[dimension]] = str(score)
    row[OVERALL_COLUMN] = overall
    row[PROVENANCE_COLUMN] = provenance
    row[NOTES_COLUMN] = notes


def _print_next_commands(input_csv: Path) -> None:
    print("")
    print("Next validation commands:")
    print(
        ".venv_full_ml_cleanroom\\Scripts\\python.exe -m src.eval.validate_manual_review "
        f"--input-csv {input_csv} "
        "--report-out reports\\manual_quality_review_sample10_validation_v1.md "
        "--json-out reports\\manual_quality_review_sample10_validation_v1.json"
    )
    print(
        ".venv_full_ml_cleanroom\\Scripts\\python.exe -m src.eval.summarize_manual_review "
        f"--input-csv {input_csv} "
        "--report-out reports\\manual_quality_review_sample10_summary_v1.md "
        "--json-out reports\\manual_quality_review_sample10_summary_v1.json"
    )


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input-csv", default=str(DEFAULT_INPUT))
    parser.add_argument("--output-csv", default="")
    parser.add_argument("--list", action="store_true", help="List case IDs and review status.")
    parser.add_argument("--show", metavar="CASE_ID", help="Show a single case for review.")
    parser.add_argument("--case-id", help="Case ID to update with reviewer labels.")
    parser.add_argument("--groundedness", type=int, choices=[0, 1, 2])
    parser.add_argument("--citation-support", type=int, choices=[0, 1, 2])
    parser.add_argument("--clarification-or-refusal", type=int, choices=[0, 1, 2])
    parser.add_argument("--domain-routing", type=int, choices=[0, 1, 2])
    parser.add_argument("--overall", choices=["yes", "no"])
    parser.add_argument(
        "--provenance",
        default="",
        help="Reviewer provenance, for example assistant_assisted_source_check_2026-05-08.",
    )
    parser.add_argument("--notes", default="")
    parser.add_argument("--write", action="store_true", help="Write the updated CSV. Without this, only preview.")
    return parser.parse_args()


def main() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    args = parse_args()
    input_csv = Path(args.input_csv)
    fieldnames, rows = _read_csv(input_csv)

    if args.list or (not args.show and not args.case_id):
        list_cases(rows)

    if args.show:
        row = _find_row(rows, args.show)
        if row is None:
            raise SystemExit(f"case not found: {args.show}")
        show_case(row)

    if args.case_id:
        row = _find_row(rows, args.case_id)
        if row is None:
            raise SystemExit(f"case not found: {args.case_id}")
        try:
            update_case(row, args)
        except ValueError as exc:
            raise SystemExit(f"invalid reviewer input: {exc}") from exc
        output_csv = Path(args.output_csv) if args.output_csv else input_csv
        if args.write:
            _write_csv(output_csv, fieldnames, rows)
            print(f"updated case {args.case_id} in {output_csv}")
            _print_next_commands(output_csv)
        else:
            print("preview only; rerun with --write to save this update")
            show_case(row)


if __name__ == "__main__":
    main()
