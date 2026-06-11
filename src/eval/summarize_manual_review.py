"""Summarize a filled manual quality-review CSV."""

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


def _read_csv(path: Path) -> list[dict[str, str]]:
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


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


def _is_yes(value: str) -> bool | None:
    normalized = str(value).strip().lower()
    if not normalized:
        return None
    if normalized in {"yes", "y", "true", "1", "pass"}:
        return True
    if normalized in {"no", "n", "false", "0", "fail"}:
        return False
    return None


def _rate(numerator: int, denominator: int) -> float | None:
    if denominator == 0:
        return None
    return numerator / denominator


def summarize(rows: list[dict[str, str]], pass_score: int) -> dict[str, Any]:
    total_rows = len(rows)
    dimension_summaries: dict[str, dict[str, Any]] = {}
    fully_scored_rows = 0
    overall_labeled_rows = 0
    overall_passed_rows = 0
    provenance_counts: dict[str, int] = {}

    for row in rows:
        scores = [_parse_score(row.get(column, "")) for column in SCORE_COLUMNS.values()]
        overall = _is_yes(row.get(OVERALL_COLUMN, ""))
        if all(score is not None for score in scores) and overall is not None:
            fully_scored_rows += 1
        if overall is not None:
            overall_labeled_rows += 1
            if overall:
                overall_passed_rows += 1
        provenance = str(row.get(PROVENANCE_COLUMN, "")).strip() or "missing"
        provenance_counts[provenance] = provenance_counts.get(provenance, 0) + 1

    for dimension, column in SCORE_COLUMNS.items():
        parsed_scores = [_parse_score(row.get(column, "")) for row in rows]
        valid_scores = [score for score in parsed_scores if score is not None]
        passed_scores = [score for score in valid_scores if score >= pass_score]
        dimension_summaries[dimension] = {
            "scored_rows": len(valid_scores),
            "passed_rows": len(passed_scores),
            "pass_rate": _rate(len(passed_scores), len(valid_scores)),
        }

    overall_pass_rate = _rate(overall_passed_rows, overall_labeled_rows)
    ready_for_verified_claim = (
        fully_scored_rows > 0
        and overall_pass_rate is not None
        and overall_pass_rate >= 0.85
        and all(
            summary["pass_rate"] is not None and summary["pass_rate"] >= 0.85
            for summary in dimension_summaries.values()
        )
    )
    if fully_scored_rows == 0:
        status = "no_completed_human_labels"
    elif ready_for_verified_claim:
        status = "manual_gate_passed"
    else:
        status = "manual_gate_not_passed"

    return {
        "generated_date": date.today().isoformat(),
        "total_rows": total_rows,
        "fully_scored_rows": fully_scored_rows,
        "overall_labeled_rows": overall_labeled_rows,
        "overall_passed_rows": overall_passed_rows,
        "overall_pass_rate": overall_pass_rate,
        "pass_score": pass_score,
        "dimension_summaries": dimension_summaries,
        "provenance_counts": provenance_counts,
        "status": status,
        "ready_for_verified_claim": ready_for_verified_claim,
    }


def _format_rate(value: float | None) -> str:
    if value is None:
        return "n/a"
    return f"{value:.4f}"


def _write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def _write_markdown(path: Path, payload: dict[str, Any], input_csv: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    lines = [
        "# Manual Quality Review Summary v1",
        "",
        f"Generated date: {payload['generated_date']}",
        f"Input CSV: `{input_csv}`",
        f"Status: `{payload['status']}`",
        f"Ready for verified review-value claim: `{payload['ready_for_verified_claim']}`",
        "",
        "## Overall",
        "",
        "| Metric | Value |",
        "| --- | --- |",
        f"| `total_rows` | `{payload['total_rows']}` |",
        f"| `fully_scored_rows` | `{payload['fully_scored_rows']}` |",
        f"| `overall_labeled_rows` | `{payload['overall_labeled_rows']}` |",
        f"| `overall_passed_rows` | `{payload['overall_passed_rows']}` |",
        f"| `overall_pass_rate` | `{_format_rate(payload['overall_pass_rate'])}` |",
        "",
        "## Dimensions",
        "",
        "| Dimension | Scored Rows | Passed Rows | Pass Rate |",
        "| --- | --- | --- | --- |",
    ]
    for dimension, summary in payload["dimension_summaries"].items():
        lines.append(
            f"| `{dimension}` | `{summary['scored_rows']}` | `{summary['passed_rows']}` | `{_format_rate(summary['pass_rate'])}` |"
        )

    lines.extend(
        [
            "",
            "## Reviewer Provenance",
            "",
            "| Provenance | Rows |",
            "| --- | --- |",
        ]
    )
    for provenance, count in sorted(payload["provenance_counts"].items()):
        lines.append(f"| `{provenance}` | `{count}` |")

    lines.extend(
        [
            "",
            "## Claim Boundary",
            "",
            "- If `fully_scored_rows = 0`, this report only proves that the summarizer works on the current CSV shape.",
            "- A passing summary proves reviewer fields are complete and meet the configured score threshold.",
            "- Do not claim independent human expert review unless reviewer provenance confirms a human reviewer filled or approved the labels.",
            "- A passing summary is still interview-demo evidence, not production policy-expert certification.",
        ]
    )
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input-csv", required=True)
    parser.add_argument("--report-out", required=True)
    parser.add_argument("--json-out", required=True)
    parser.add_argument("--pass-score", type=int, default=2, choices=[1, 2])
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    input_csv = Path(args.input_csv)
    rows = _read_csv(input_csv)
    payload = summarize(rows, args.pass_score)
    _write_json(Path(args.json_out), payload)
    _write_markdown(Path(args.report_out), payload, input_csv)
    print(f"status: {payload['status']}")
    print(f"fully_scored_rows: {payload['fully_scored_rows']}")
    print(f"wrote markdown report to {args.report_out}")
    print(f"wrote json report to {args.json_out}")


if __name__ == "__main__":
    main()
