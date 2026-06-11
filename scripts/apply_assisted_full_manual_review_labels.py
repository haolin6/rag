"""Apply the 48-row assistant-assisted source-check review labels.

The labels are explicit review outputs, not model predictions. The provenance
value is intentionally recorded so downstream reports cannot misrepresent this
as independent expert human review.
"""

from __future__ import annotations

import argparse
import csv
import json
from datetime import date
from pathlib import Path
from typing import Any


PROVENANCE = "assistant_assisted_source_check_2026-05-08"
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


EXPECTED_CASE_IDS = [
    "local_quality_v1_001",
    "local_quality_v1_002",
    "local_quality_v1_003",
    "local_quality_v1_004",
    "local_quality_v1_005",
    "local_quality_v1_006",
    "local_quality_v1_007",
    "local_quality_v1_008",
    "local_quality_v1_009",
    "local_quality_v1_010",
    "local_quality_v1_011",
    "local_quality_v1_012",
    "local_quality_v1_013",
    "local_quality_v1_014",
    "local_quality_v1_015",
    "local_quality_v1_016",
    "local_quality_v1_017",
    "local_quality_v1_018",
    "local_quality_v1_019",
    "local_quality_v1_020",
    "local_quality_v1_021",
    "local_quality_v1_022",
    "local_quality_v1_023",
    "local_quality_v1_024",
    "local_quality_v1_025",
    "local_quality_v1_026",
    "local_quality_v1_027",
    "local_quality_v1_028",
    "local_quality_v1_029",
    "local_quality_v1_030",
    "local_quality_v1_031",
    "local_quality_v1_032",
    "boundary_para_v1_001",
    "boundary_para_v1_002",
    "boundary_para_v1_003",
    "boundary_para_v1_004",
    "boundary_para_v1_005",
    "boundary_para_v1_006",
    "boundary_para_v1_007",
    "boundary_para_v1_008",
    "boundary_para_v1_009",
    "boundary_para_v1_010",
    "boundary_para_v1_011",
    "boundary_para_v1_012",
    "boundary_para_v1_013",
    "boundary_para_v1_014",
    "boundary_para_v1_015",
    "boundary_para_v1_016",
]


DEFAULT_LABEL = {
    "groundedness": 2,
    "citation_support": 2,
    "clarification_or_refusal": 2,
    "domain_routing": 2,
    "overall": "yes",
    "notes": "",
}


LABEL_OVERRIDES = {
    "local_quality_v1_013": {
        "clarification_or_refusal": 1,
        "notes": (
            "Fallback avoided routing a consumer refund issue into IRS or Federal Student Aid, "
            "but it should explicitly say the issue is outside the supported public-service domains."
        ),
    },
    "boundary_para_v1_011": {
        "clarification_or_refusal": 1,
        "notes": (
            "Fallback avoided IRS misroute, but clarification could be stronger by saying the "
            "consumer refund issue is outside the four supported domains."
        ),
    },
    "boundary_para_v1_012": {
        "groundedness": 1,
        "notes": (
            "Core COBRA SEP answer is supported, but the extra Part B penalty sentence is "
            "off-topic for a Part D plan-change query."
        ),
    },
    "boundary_para_v1_015": {
        "groundedness": 1,
        "overall": "no",
        "notes": (
            "The answer correctly states that extension to file does not extend payment time, "
            "but it omits the user's payment-plan question, so final task success is incomplete."
        ),
    },
    "boundary_para_v1_016": {
        "groundedness": 1,
        "notes": (
            "Core COBRA SEP / Part D answer is supported, but the extra Part B penalty sentence "
            "is off-topic for this Part D plan-change query."
        ),
    },
}


def _read_csv(path: Path) -> tuple[list[str], list[dict[str, str]]]:
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        return list(reader.fieldnames or []), list(reader)


def _write_csv(path: Path, fieldnames: list[str], rows: list[dict[str, str]]) -> None:
    for column in REVIEW_COLUMNS:
        if column not in fieldnames:
            fieldnames.append(column)
    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def _label_for(case_id: str) -> dict[str, Any]:
    label = dict(DEFAULT_LABEL)
    label.update(LABEL_OVERRIDES.get(case_id, {}))
    return label


def _validate_case_ids(rows: list[dict[str, str]]) -> None:
    actual = [row.get("case_id", "") for row in rows]
    missing = [case_id for case_id in EXPECTED_CASE_IDS if case_id not in actual]
    extra = [case_id for case_id in actual if case_id not in EXPECTED_CASE_IDS]
    if missing or extra or len(actual) != len(EXPECTED_CASE_IDS):
        raise ValueError(
            "manual review pack case IDs do not match expected full-pack set: "
            f"missing={missing}, extra={extra}, actual_count={len(actual)}"
        )


def apply_labels(rows: list[dict[str, str]]) -> dict[str, Any]:
    _validate_case_ids(rows)
    non_perfect_rows: list[dict[str, Any]] = []
    for row in rows:
        case_id = row.get("case_id", "")
        label = _label_for(case_id)
        row[SCORE_COLUMNS["groundedness"]] = str(label["groundedness"])
        row[SCORE_COLUMNS["citation_support"]] = str(label["citation_support"])
        row[SCORE_COLUMNS["clarification_or_refusal"]] = str(label["clarification_or_refusal"])
        row[SCORE_COLUMNS["domain_routing"]] = str(label["domain_routing"])
        row[OVERALL_COLUMN] = str(label["overall"])
        row[PROVENANCE_COLUMN] = PROVENANCE
        row[NOTES_COLUMN] = str(label["notes"])
        if (
            any(int(row[column]) < 2 for column in SCORE_COLUMNS.values())
            or str(label["overall"]).lower() != "yes"
        ):
            non_perfect_rows.append(
                {
                    "case_id": case_id,
                    "scores": {
                        dimension: int(row[column])
                        for dimension, column in SCORE_COLUMNS.items()
                    },
                    "overall": label["overall"],
                    "notes": label["notes"],
                }
            )

    return {
        "generated_date": date.today().isoformat(),
        "provenance": PROVENANCE,
        "total_rows": len(rows),
        "labeled_rows": len(rows),
        "non_perfect_rows": non_perfect_rows,
        "non_perfect_count": len(non_perfect_rows),
        "claim_boundary": (
            "These are assistant-assisted source-check labels. They support a full-pack "
            "assisted-review claim, not an independent human expert review claim."
        ),
    }


def _write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def _write_report(path: Path, payload: dict[str, Any]) -> None:
    lines = [
        "# Assisted Full Manual Review Label Application",
        "",
        f"Generated date: {payload['generated_date']}",
        f"Provenance: `{payload['provenance']}`",
        f"Total rows: `{payload['total_rows']}`",
        f"Labeled rows: `{payload['labeled_rows']}`",
        f"Non-perfect rows: `{payload['non_perfect_count']}`",
        "",
        "## Non-Perfect Rows",
        "",
        "| Case ID | Overall | Scores | Notes |",
        "| --- | --- | --- | --- |",
    ]
    for row in payload["non_perfect_rows"]:
        lines.append(
            f"| `{row['case_id']}` | `{row['overall']}` | `{row['scores']}` | {row['notes']} |"
        )
    if not payload["non_perfect_rows"]:
        lines.append("| n/a | n/a | n/a | n/a |")
    lines.extend(["", "## Claim Boundary", "", payload["claim_boundary"]])
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input-csv", default="reports/manual_quality_review_pack_v1.csv")
    parser.add_argument("--output-csv", default="")
    parser.add_argument("--json-out", default="reports/manual_quality_review_full48_label_application_v1.json")
    parser.add_argument("--report-out", default="reports/manual_quality_review_full48_label_application_v1.md")
    parser.add_argument("--write", action="store_true")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    input_csv = Path(args.input_csv)
    output_csv = Path(args.output_csv) if args.output_csv else input_csv
    fieldnames, rows = _read_csv(input_csv)
    payload = apply_labels(rows)
    _write_json(Path(args.json_out), payload)
    _write_report(Path(args.report_out), payload)
    if args.write:
        _write_csv(output_csv, fieldnames, rows)
        print(f"updated labels in {output_csv}")
    else:
        print("preview only; rerun with --write to update CSV")
    print(f"labeled_rows: {payload['labeled_rows']}")
    print(f"non_perfect_count: {payload['non_perfect_count']}")
    print(f"wrote json report to {args.json_out}")
    print(f"wrote markdown report to {args.report_out}")


if __name__ == "__main__":
    main()
