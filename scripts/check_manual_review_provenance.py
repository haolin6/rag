"""Check that manual-review labels carry reviewer provenance.

This is a lightweight regression check for the sample review gate. It avoids
pytest so the project verification runner can execute it in clean environments.
"""

from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path
from typing import Any


SCORE_COLUMNS = [
    "reviewer_groundedness_score_0_2",
    "reviewer_citation_support_score_0_2",
    "reviewer_clarification_or_refusal_score_0_2",
    "reviewer_domain_routing_score_0_2",
]
OVERALL_COLUMN = "reviewer_overall_pass_yes_no"
PROVENANCE_COLUMN = "reviewer_provenance"


def _read_csv(path: Path) -> tuple[list[str], list[dict[str, str]]]:
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        return list(reader.fieldnames or []), list(reader)


def _read_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def _has_review_values(row: dict[str, str]) -> bool:
    return any(str(row.get(column, "")).strip() for column in [*SCORE_COLUMNS, OVERALL_COLUMN])


def check(
    *,
    input_csv: Path,
    validation_json: Path,
    summary_json: Path,
    expected_provenance: str,
) -> dict[str, Any]:
    fieldnames, rows = _read_csv(input_csv)
    validation = _read_json(validation_json)
    summary = _read_json(summary_json)

    errors: list[str] = []
    if PROVENANCE_COLUMN not in fieldnames:
        errors.append(f"missing column: {PROVENANCE_COLUMN}")

    reviewed_rows = [row for row in rows if _has_review_values(row)]
    rows_with_provenance = [row for row in reviewed_rows if row.get(PROVENANCE_COLUMN, "").strip()]
    rows_with_expected_provenance = [
        row for row in reviewed_rows if row.get(PROVENANCE_COLUMN, "").strip() == expected_provenance
    ]

    if len(rows_with_provenance) != len(reviewed_rows):
        errors.append(
            f"reviewed rows without provenance: {len(reviewed_rows) - len(rows_with_provenance)}"
        )
    if len(rows_with_expected_provenance) != len(reviewed_rows):
        errors.append(
            "reviewed rows with unexpected provenance: "
            f"{len(reviewed_rows) - len(rows_with_expected_provenance)}"
        )
    if validation.get("rows_with_provenance") != len(rows_with_provenance):
        errors.append(
            "validation rows_with_provenance mismatch: "
            f"{validation.get('rows_with_provenance')} != {len(rows_with_provenance)}"
        )

    provenance_counts = summary.get("provenance_counts", {})
    if provenance_counts.get(expected_provenance) != len(rows_with_expected_provenance):
        errors.append(
            "summary provenance count mismatch: "
            f"{provenance_counts.get(expected_provenance)} != {len(rows_with_expected_provenance)}"
        )
    if provenance_counts.get("missing"):
        errors.append(f"summary contains missing provenance rows: {provenance_counts.get('missing')}")

    return {
        "input_csv": str(input_csv),
        "validation_json": str(validation_json),
        "summary_json": str(summary_json),
        "expected_provenance": expected_provenance,
        "total_rows": len(rows),
        "reviewed_rows": len(reviewed_rows),
        "rows_with_provenance": len(rows_with_provenance),
        "rows_with_expected_provenance": len(rows_with_expected_provenance),
        "errors": errors,
        "status": "PASS" if not errors else "FAIL",
    }


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input-csv", required=True)
    parser.add_argument("--validation-json", required=True)
    parser.add_argument("--summary-json", required=True)
    parser.add_argument("--expected-provenance", required=True)
    parser.add_argument("--json-out", default="")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    payload = check(
        input_csv=Path(args.input_csv),
        validation_json=Path(args.validation_json),
        summary_json=Path(args.summary_json),
        expected_provenance=args.expected_provenance,
    )
    if args.json_out:
        output = Path(args.json_out)
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"status: {payload['status']}")
    print(f"reviewed_rows: {payload['reviewed_rows']}")
    print(f"rows_with_provenance: {payload['rows_with_provenance']}")
    if payload["errors"]:
        print("errors:")
        for error in payload["errors"]:
            print(f"- {error}")
        raise SystemExit(1)


if __name__ == "__main__":
    main()
