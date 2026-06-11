"""Check that the sample review subset is consistent with the full review pack."""

from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path
from typing import Any


BASE_COLUMNS = [
    "source_case_file",
    "source_prediction_file",
    "case_id",
    "query",
    "expected_domain",
    "predicted_domain",
    "expected_need_clarification",
    "predicted_needs_clarification",
    "used_tool",
    "expected_source_substrings",
    "citations",
    "answer",
]


def _read_csv(path: Path) -> list[dict[str, str]]:
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def check(full_csv: Path, subset_csv: Path) -> dict[str, Any]:
    full_rows = _read_csv(full_csv)
    subset_rows = _read_csv(subset_csv)
    full_by_id = {row.get("case_id", ""): row for row in full_rows}
    errors: list[str] = []
    mismatches: list[dict[str, str]] = []

    for subset_row in subset_rows:
        case_id = subset_row.get("case_id", "")
        full_row = full_by_id.get(case_id)
        if full_row is None:
            errors.append(f"subset case not found in full pack: {case_id}")
            continue
        for column in BASE_COLUMNS:
            if subset_row.get(column, "") != full_row.get(column, ""):
                mismatches.append(
                    {
                        "case_id": case_id,
                        "column": column,
                        "full_value": full_row.get(column, ""),
                        "subset_value": subset_row.get(column, ""),
                    }
                )

    duplicate_subset_ids = sorted(
        case_id
        for case_id in {row.get("case_id", "") for row in subset_rows}
        if [row.get("case_id", "") for row in subset_rows].count(case_id) > 1
    )
    if duplicate_subset_ids:
        errors.append(f"duplicate subset case ids: {', '.join(duplicate_subset_ids)}")

    return {
        "full_csv": str(full_csv),
        "subset_csv": str(subset_csv),
        "full_rows": len(full_rows),
        "subset_rows": len(subset_rows),
        "checked_columns": BASE_COLUMNS,
        "mismatch_count": len(mismatches),
        "mismatches": mismatches[:20],
        "errors": errors,
        "status": "PASS" if not errors and not mismatches else "FAIL",
    }


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--full-csv", required=True)
    parser.add_argument("--subset-csv", required=True)
    parser.add_argument("--json-out", default="")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    payload = check(full_csv=Path(args.full_csv), subset_csv=Path(args.subset_csv))
    if args.json_out:
        output = Path(args.json_out)
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"status: {payload['status']}")
    print(f"full_rows: {payload['full_rows']}")
    print(f"subset_rows: {payload['subset_rows']}")
    print(f"mismatch_count: {payload['mismatch_count']}")
    if payload["errors"]:
        print("errors:")
        for error in payload["errors"]:
            print(f"- {error}")
    if payload["status"] != "PASS":
        raise SystemExit(1)


if __name__ == "__main__":
    main()
