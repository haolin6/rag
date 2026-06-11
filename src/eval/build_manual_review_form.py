"""Build a human-friendly manual-review form from a review CSV."""

from __future__ import annotations

import argparse
import csv
from datetime import date
from pathlib import Path


REVIEW_COLUMNS = [
    "reviewer_groundedness_score_0_2",
    "reviewer_citation_support_score_0_2",
    "reviewer_clarification_or_refusal_score_0_2",
    "reviewer_domain_routing_score_0_2",
    "reviewer_overall_pass_yes_no",
    "reviewer_notes",
]


def _read_csv(path: Path) -> list[dict[str, str]]:
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def _quote_block(value: str) -> list[str]:
    text = str(value).strip()
    if not text:
        return ["> n/a"]
    return [f"> {line}" if line else ">" for line in text.splitlines()]


def _split_citations(value: str) -> list[str]:
    citations = [item.strip() for item in str(value).split(";") if item.strip()]
    return citations or ["n/a"]


def _score_snapshot(row: dict[str, str]) -> str:
    filled = [column for column in REVIEW_COLUMNS if str(row.get(column, "")).strip()]
    if not filled:
        return "not_filled"
    return "partially_or_fully_filled"


def _write_form(
    path: Path,
    *,
    input_csv: Path,
    rows: list[dict[str, str]],
    title: str,
) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    lines = [
        f"# {title}",
        "",
        f"Generated date: {date.today().isoformat()}",
        f"Input CSV: `{input_csv}`",
        f"Cases: `{len(rows)}`",
        "",
        "## Purpose",
        "",
        "This form is a reading-first companion to the CSV review sheet. It makes the query, model answer, citations, routing decision, and expected behavior easier to inspect before filling reviewer columns in the CSV.",
        "",
        "It is not a completed review result. Scores must still be entered in the CSV by a human reviewer.",
        "",
        "## Scoring Rubric",
        "",
        "Use `0 / 1 / 2` for the four score columns:",
        "",
        "- `2`: clearly correct and supported.",
        "- `1`: partially correct, incomplete, weakly supported, or acceptable but not strong.",
        "- `0`: incorrect, unsupported, misleading, unsafe, or outside the evidence boundary.",
        "",
        "Use `yes` or `no` for `reviewer_overall_pass_yes_no`.",
        "",
        "## Reviewer Workflow",
        "",
        "1. Read each case below.",
        "2. Fill the reviewer columns in the source CSV.",
        "3. Rerun the summary command:",
        "",
        "```powershell",
        ".venv_full_ml_cleanroom\\Scripts\\python.exe -m src.eval.summarize_manual_review --input-csv reports\\manual_quality_review_sample10_v1.csv --report-out reports\\manual_quality_review_sample10_summary_v1.md --json-out reports\\manual_quality_review_sample10_summary_v1.json",
        "```",
        "",
        "## Cases",
        "",
    ]

    for index, row in enumerate(rows, start=1):
        lines.extend(
            [
                f"### {index}. `{row.get('case_id', '')}`",
                "",
                "| Field | Value |",
                "| --- | --- |",
                f"| Review status | `{_score_snapshot(row)}` |",
                f"| Review subset reason | {row.get('review_subset_reason', '') or 'n/a'} |",
                f"| Expected domain | `{row.get('expected_domain', '')}` |",
                f"| Predicted domain | `{row.get('predicted_domain', '')}` |",
                f"| Predicted confidence | `{row.get('predicted_confidence', '')}` |",
                f"| Expected needs clarification | `{row.get('expected_need_clarification', '')}` |",
                f"| Predicted needs clarification | `{row.get('predicted_needs_clarification', '')}` |",
                f"| Expected final task success | `{row.get('expected_final_task_success', '')}` |",
                f"| Predicted final task success | `{row.get('predicted_final_task_success', '')}` |",
                f"| Used tool | `{row.get('used_tool', '')}` |",
                f"| Citation count | `{row.get('citation_count', '')}` |",
                "",
                "Query:",
                "",
                *_quote_block(row.get("query", "")),
                "",
                "Model answer:",
                "",
                *_quote_block(row.get("answer", "")),
                "",
                "Citations:",
                "",
            ]
        )
        for citation_index, citation in enumerate(_split_citations(row.get("citations", "")), start=1):
            lines.append(f"{citation_index}. {citation}")
        lines.extend(
            [
                "",
                "Expected source substring(s):",
                "",
                *_quote_block(row.get("expected_source_substrings", "")),
                "",
                "Fill in CSV:",
                "",
                "- `reviewer_groundedness_score_0_2`: ",
                "- `reviewer_citation_support_score_0_2`: ",
                "- `reviewer_clarification_or_refusal_score_0_2`: ",
                "- `reviewer_domain_routing_score_0_2`: ",
                "- `reviewer_overall_pass_yes_no`: ",
                "- `reviewer_notes`: ",
                "",
            ]
        )

    lines.extend(
        [
            "## Claim Boundary",
            "",
            "- This form proves only that a review interface exists for the sample10 subset.",
            "- It does not prove that human review has been completed.",
            "- The verified claim remains blocked until the CSV reviewer fields are filled and the summary reports scored rows.",
        ]
    )
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input-csv", required=True)
    parser.add_argument("--report-out", required=True)
    parser.add_argument("--title", default="Manual Quality Review Sample10 Form v1")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    input_csv = Path(args.input_csv)
    rows = _read_csv(input_csv)
    _write_form(Path(args.report_out), input_csv=input_csv, rows=rows, title=args.title)
    print(f"cases: {len(rows)}")
    print(f"wrote review form to {args.report_out}")


if __name__ == "__main__":
    main()
