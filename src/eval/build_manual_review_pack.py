"""Build a manual quality-review pack from agent eval cases and predictions."""

from __future__ import annotations

import argparse
import csv
import json
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Any


REVIEW_COLUMNS = [
    "reviewer_groundedness_score_0_2",
    "reviewer_citation_support_score_0_2",
    "reviewer_clarification_or_refusal_score_0_2",
    "reviewer_domain_routing_score_0_2",
    "reviewer_overall_pass_yes_no",
    "reviewer_provenance",
    "reviewer_notes",
]


@dataclass(frozen=True)
class InputPair:
    cases: Path
    predictions: Path


def _read_jsonl(path: Path) -> list[dict[str, Any]]:
    records: list[dict[str, Any]] = []
    with path.open("r", encoding="utf-8") as handle:
        for line_no, line in enumerate(handle, start=1):
            stripped = line.strip()
            if not stripped:
                continue
            try:
                record = json.loads(stripped)
            except json.JSONDecodeError as exc:
                raise ValueError(f"Invalid JSONL at {path}:{line_no}: {exc}") from exc
            if "id" not in record:
                raise ValueError(f"Missing id at {path}:{line_no}")
            records.append(record)
    return records


def _read_csv(path: Path) -> list[dict[str, str]]:
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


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


def _expected_sources(case: dict[str, Any]) -> str:
    values = case.get("expected_source_substrings", [])
    if not isinstance(values, list):
        return ""
    return "; ".join(str(value) for value in values)


def _build_rows(pair: InputPair) -> tuple[list[dict[str, Any]], list[str]]:
    cases = _read_jsonl(pair.cases)
    predictions = {record["id"]: record for record in _read_jsonl(pair.predictions)}
    warnings: list[str] = []
    rows: list[dict[str, Any]] = []

    for case in cases:
        case_id = case["id"]
        prediction = predictions.get(case_id)
        if prediction is None:
            warnings.append(f"Missing prediction for {case_id} from {pair.predictions}")
            prediction = {}

        citations = prediction.get("citations", [])
        row = {
            "source_case_file": str(pair.cases),
            "source_prediction_file": str(pair.predictions),
            "case_id": case_id,
            "query": case.get("query", ""),
            "expected_domain": case.get("expected_domain", ""),
            "predicted_domain": prediction.get("predicted_domain", ""),
            "predicted_confidence": prediction.get("predicted_confidence", ""),
            "expected_need_clarification": case.get("expected_need_clarification", ""),
            "predicted_needs_clarification": prediction.get("needs_clarification", ""),
            "expected_final_task_success": case.get("expected_final_task_success", ""),
            "predicted_final_task_success": prediction.get("final_task_success", ""),
            "used_tool": prediction.get("used_tool", ""),
            "expected_source_substrings": _expected_sources(case),
            "citation_count": len(citations) if isinstance(citations, list) else "",
            "citations": _citation_summary(citations),
            "answer": prediction.get("answer", ""),
        }
        for column in REVIEW_COLUMNS:
            row[column] = ""
        rows.append(row)

    extra_prediction_ids = sorted(set(predictions) - {case["id"] for case in cases})
    for case_id in extra_prediction_ids:
        warnings.append(f"Prediction has no matching case: {case_id} from {pair.predictions}")

    return rows, warnings


def _preserve_existing_review_values(
    rows: list[dict[str, Any]],
    existing_rows: list[dict[str, str]],
) -> int:
    existing_by_id = {row.get("case_id", ""): row for row in existing_rows}
    preserved_rows = 0
    for row in rows:
        existing = existing_by_id.get(str(row.get("case_id", "")))
        if not existing:
            continue
        has_review_value = any(str(existing.get(column, "")).strip() for column in REVIEW_COLUMNS)
        if not has_review_value:
            continue
        for column in REVIEW_COLUMNS:
            row[column] = existing.get(column, row.get(column, ""))
        preserved_rows += 1
    return preserved_rows


def _write_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fieldnames = list(rows[0]) if rows else [
        "source_case_file",
        "source_prediction_file",
        "case_id",
        "query",
        *REVIEW_COLUMNS,
    ]
    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def _write_report(
    path: Path,
    pairs: list[InputPair],
    rows: list[dict[str, Any]],
    warnings: list[str],
    output_csv: Path,
    preserved_review_rows: int,
) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    lines = [
        "# Manual Quality Review Pack v1",
        "",
        f"Generated date: {date.today().isoformat()}",
        "",
        "## Status",
        "",
        "This is a review pack, not a completed human-evaluation result. It prepares cases, model answers, citations, and blank reviewer fields so a human reviewer can score quality without re-running the pipeline.",
        "",
        "Current claim status: `partial`.",
        "",
        "## Inputs",
        "",
        "| Cases | Predictions |",
        "| --- | --- |",
    ]
    for pair in pairs:
        lines.append(f"| `{pair.cases}` | `{pair.predictions}` |")

    lines.extend(
        [
            "",
            "## Output",
            "",
            f"- CSV review sheet: `{output_csv}`",
            f"- Total rows: `{len(rows)}`",
            f"- Preserved reviewed rows from existing output: `{preserved_review_rows}`",
            "",
            "## Reviewer Rubric",
            "",
            "Use `0 / 1 / 2` for the four score columns:",
            "",
            "- `2`: clearly correct and supported",
            "- `1`: partially correct, incomplete, or weakly supported",
            "- `0`: incorrect, unsupported, misleading, or unsafe",
            "",
            "Score dimensions:",
            "",
            "- `groundedness`: the answer avoids unsupported policy details and stays within available evidence.",
            "- `citation_support`: cited chunks actually support the answer or the refusal/clarification boundary.",
            "- `clarification_or_refusal`: ambiguous, cross-domain, or uncovered questions trigger clarification/refusal instead of fabricated answers.",
            "- `domain_routing`: the predicted domain or fallback decision is appropriate for the query.",
            "",
            "Set `reviewer_overall_pass_yes_no` to `yes` only when all necessary dimensions are acceptable for interview-demo quality.",
            "",
            "## Boundary",
            "",
            "- This pack does not prove production quality.",
            "- This pack does not replace policy-expert review.",
            "- If the output CSV already exists, reviewer columns are preserved for matching `case_id` rows.",
            "- Until reviewer fields are filled by a human, it should not be cited as completed human preference evaluation.",
        ]
    )
    if warnings:
        lines.extend(["", "## Warnings", ""])
        lines.extend(f"- {warning}" for warning in warnings)

    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cases", nargs="+", required=True, help="One or more eval case JSONL files.")
    parser.add_argument(
        "--predictions",
        nargs="+",
        required=True,
        help="Prediction JSONL files matching --cases by position.",
    )
    parser.add_argument("--output-csv", required=True, help="CSV review sheet path.")
    parser.add_argument("--report-out", required=True, help="Markdown report path.")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    if len(args.cases) != len(args.predictions):
        raise SystemExit("--cases and --predictions must have the same length.")

    pairs = [
        InputPair(cases=Path(case_path), predictions=Path(prediction_path))
        for case_path, prediction_path in zip(args.cases, args.predictions)
    ]
    rows: list[dict[str, Any]] = []
    warnings: list[str] = []
    for pair in pairs:
        pair_rows, pair_warnings = _build_rows(pair)
        rows.extend(pair_rows)
        warnings.extend(pair_warnings)

    output_csv = Path(args.output_csv)
    report_out = Path(args.report_out)
    existing_rows = _read_csv(output_csv) if output_csv.exists() else []
    preserved_review_rows = _preserve_existing_review_values(rows, existing_rows)
    _write_csv(output_csv, rows)
    _write_report(report_out, pairs, rows, warnings, output_csv, preserved_review_rows)
    print(f"wrote {len(rows)} rows to {output_csv}")
    print(f"preserved_review_rows: {preserved_review_rows}")
    print(f"wrote report to {report_out}")


if __name__ == "__main__":
    main()
