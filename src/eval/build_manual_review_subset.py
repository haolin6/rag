"""Build a small prioritized manual-review subset from a full review pack."""

from __future__ import annotations

import argparse
import csv
from datetime import date
from pathlib import Path
from typing import Any


DEFAULT_PRIORITIES = {
    "local_quality_v1_001": "StudentAid retrieval answer with policy citation.",
    "local_quality_v1_003": "StudentAid status query that should clarify instead of hallucinating account status.",
    "local_quality_v1_004": "SSA retrieval answer with simple factual policy boundary.",
    "local_quality_v1_006": "IRS retrieval answer about payment plan types.",
    "local_quality_v1_008": "Medicare retrieval answer about late enrollment penalty.",
    "boundary_para_v1_001": "Colloquial SSA plus Medicare cross-domain fallback.",
    "boundary_para_v1_003": "IRS plus FAFSA misleading cross-domain relationship.",
    "boundary_para_v1_011": "Consumer refund query with misleading IRS keyword.",
    "boundary_para_v1_014": "Medigap overseas emergency unsupported-adjacent fallback.",
    "boundary_para_v1_012": "Typo and COBRA/Medicare SEP retrieval answer.",
}
REVIEW_COLUMNS = [
    "reviewer_groundedness_score_0_2",
    "reviewer_citation_support_score_0_2",
    "reviewer_clarification_or_refusal_score_0_2",
    "reviewer_domain_routing_score_0_2",
    "reviewer_overall_pass_yes_no",
    "reviewer_provenance",
    "reviewer_notes",
]


def _read_csv(path: Path) -> list[dict[str, str]]:
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def _select_rows(
    rows: list[dict[str, str]],
    preferred_ids: list[str],
    max_rows: int,
) -> list[dict[str, str]]:
    by_id = {row.get("case_id", ""): row for row in rows}
    selected: list[dict[str, str]] = []
    seen: set[str] = set()
    for case_id in preferred_ids:
        row = by_id.get(case_id)
        if row is None:
            continue
        copied = dict(row)
        copied["review_subset_reason"] = DEFAULT_PRIORITIES.get(case_id, "Prioritized manual-review sample.")
        selected.append(copied)
        seen.add(case_id)
        if len(selected) >= max_rows:
            return selected

    for row in rows:
        case_id = row.get("case_id", "")
        if case_id in seen:
            continue
        copied = dict(row)
        copied["review_subset_reason"] = "Backfilled because preferred sample was missing."
        selected.append(copied)
        if len(selected) >= max_rows:
            break
    return selected


def _preserve_existing_review_values(
    selected_rows: list[dict[str, str]],
    existing_rows: list[dict[str, str]],
) -> int:
    existing_by_id = {row.get("case_id", ""): row for row in existing_rows}
    preserved_rows = 0
    for row in selected_rows:
        existing = existing_by_id.get(row.get("case_id", ""))
        if not existing:
            continue
        has_review_value = any(str(existing.get(column, "")).strip() for column in REVIEW_COLUMNS)
        if not has_review_value:
            continue
        for column in REVIEW_COLUMNS:
            row[column] = existing.get(column, row.get(column, ""))
        preserved_rows += 1
    return preserved_rows


def _fieldnames(rows: list[dict[str, str]]) -> list[str]:
    if not rows:
        return ["review_subset_reason"]
    base = list(rows[0].keys())
    if "reviewer_provenance" not in base:
        insert_at = base.index("reviewer_notes") if "reviewer_notes" in base else len(base)
        base = base[:insert_at] + ["reviewer_provenance"] + base[insert_at:]
    if "review_subset_reason" in base:
        base.remove("review_subset_reason")
    if "case_id" in base:
        index = base.index("case_id") + 1
        return base[:index] + ["review_subset_reason"] + base[index:]
    return ["review_subset_reason"] + base


def _write_csv(path: Path, rows: list[dict[str, str]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fieldnames = _fieldnames(rows)
    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def _write_report(
    path: Path,
    *,
    input_csv: Path,
    output_csv: Path,
    selected_rows: list[dict[str, str]],
    preserved_review_rows: int,
) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    lines = [
        "# Manual Quality Review Sample10 v1",
        "",
        f"Generated date: {date.today().isoformat()}",
        "",
        "## Status",
        "",
        "This is a prioritized subset for human review. It is not a completed human-review result.",
        "",
        "## Input And Output",
        "",
        f"- Input CSV: `{input_csv}`",
        f"- Output CSV: `{output_csv}`",
        f"- Selected rows: `{len(selected_rows)}`",
        f"- Preserved reviewed rows from existing output: `{preserved_review_rows}`",
        "",
        "## Selected Cases",
        "",
        "| Case ID | Expected Domain | Used Tool | Reason |",
        "| --- | --- | --- | --- |",
    ]
    for row in selected_rows:
        lines.append(
            "| `{case_id}` | `{domain}` | `{tool}` | {reason} |".format(
                case_id=row.get("case_id", ""),
                domain=row.get("expected_domain", ""),
                tool=row.get("used_tool", ""),
                reason=row.get("review_subset_reason", ""),
            )
        )
    lines.extend(
        [
            "",
            "## Reviewer Instruction",
            "",
            "Fill the same reviewer columns used by the full review pack:",
            "",
            "- `reviewer_groundedness_score_0_2`",
            "- `reviewer_citation_support_score_0_2`",
            "- `reviewer_clarification_or_refusal_score_0_2`",
            "- `reviewer_domain_routing_score_0_2`",
            "- `reviewer_overall_pass_yes_no`",
            "- `reviewer_notes`",
            "",
            "Then summarize only this subset with:",
            "",
            "```powershell",
            ".venv_full_ml_cleanroom\\Scripts\\python.exe -m src.eval.summarize_manual_review --input-csv reports\\manual_quality_review_sample10_v1.csv --report-out reports\\manual_quality_review_sample10_summary_v1.md --json-out reports\\manual_quality_review_sample10_summary_v1.json",
            "```",
            "",
            "## Claim Boundary",
            "",
            "- This subset is a lower-burden entry point for human review.",
            "- If the output CSV already exists, reviewer columns are preserved for matching `case_id` rows.",
            "- It does not replace the 48-row full review pack.",
            "- Until reviewer fields are filled, it cannot be cited as completed human review.",
        ]
    )
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input-csv", required=True)
    parser.add_argument("--output-csv", required=True)
    parser.add_argument("--report-out", required=True)
    parser.add_argument("--max-rows", type=int, default=10)
    parser.add_argument("--preferred-ids", nargs="*", default=list(DEFAULT_PRIORITIES))
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    input_csv = Path(args.input_csv)
    output_csv = Path(args.output_csv)
    rows = _read_csv(input_csv)
    selected_rows = _select_rows(rows, args.preferred_ids, args.max_rows)
    existing_rows = _read_csv(output_csv) if output_csv.exists() else []
    preserved_review_rows = _preserve_existing_review_values(selected_rows, existing_rows)
    _write_csv(output_csv, selected_rows)
    _write_report(
        Path(args.report_out),
        input_csv=input_csv,
        output_csv=output_csv,
        selected_rows=selected_rows,
        preserved_review_rows=preserved_review_rows,
    )
    print(f"selected_rows: {len(selected_rows)}")
    print(f"preserved_review_rows: {preserved_review_rows}")
    print(f"wrote csv to {output_csv}")
    print(f"wrote report to {args.report_out}")


if __name__ == "__main__":
    main()
