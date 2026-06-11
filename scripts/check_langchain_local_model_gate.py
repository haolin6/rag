"""Validate the LangChain + local-model evidence bundle.

This is an evidence gate, not a generation runner. It checks existing artifacts
from the heavy local-model path so the project can claim only what is supported:

- 10-case `agent_dialogue_eval_v1` verifies path execution.
- 32-case `agent_dialogue_local_model_quality_v1` is the stronger automated
  answer-quality evidence.
- manual review artifacts may sample from the 32-case predictions, but do not
  turn the full 32/48 rows into independent human review.
"""

from __future__ import annotations

import argparse
import csv
import json
from datetime import date
from pathlib import Path
from typing import Any


METRICS = [
    "domain_accuracy",
    "grounded_answer_rate",
    "citation_support_rate",
    "clarification_accuracy",
    "final_task_success_rate",
]
FORBIDDEN_ERROR_PATTERNS = [
    "Traceback",
    "ERROR",
    "NoneType",
    "default_policy_retrieval",
    "generic_policy_question",
]
GENERIC_INTRO_PATTERNS = [
    "您好！我是学生资助领域的公共服务路由助手",
    "请告诉我您具体想了解的内容",
]


def _read_jsonl(path: Path) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    with path.open("r", encoding="utf-8") as handle:
        for line in handle:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows


def _read_metrics(path: Path) -> dict[str, float]:
    metrics: dict[str, float] = {}
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        for row in reader:
            metric = row.get("metric")
            value = row.get("value")
            if metric and value:
                metrics[metric] = float(value)
    return metrics


def _read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def _prediction_by_id(rows: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    return {str(row.get("id")): row for row in rows}


def _check_eval_bundle(
    *,
    label: str,
    cases_path: Path,
    predictions_path: Path,
    details_path: Path,
    metrics_path: Path,
    min_case_count: int,
    strict_quality: bool,
) -> dict[str, Any]:
    errors: list[str] = []
    warnings: list[str] = []
    cases = _read_jsonl(cases_path)
    predictions = _read_jsonl(predictions_path)
    details = _read_jsonl(details_path)
    metrics = _read_metrics(metrics_path)
    predictions_by_id = _prediction_by_id(predictions)

    if len(cases) != len(predictions):
        errors.append(f"{label}: case/prediction count mismatch: {len(cases)} vs {len(predictions)}")
    if len(details) != len(cases):
        errors.append(f"{label}: details/case count mismatch: {len(details)} vs {len(cases)}")
    if len(cases) < min_case_count:
        errors.append(f"{label}: expected at least {min_case_count} cases, got {len(cases)}")

    metric_errors: list[str] = []
    for metric in METRICS:
        value = metrics.get(metric)
        if value != 1.0:
            metric_errors.append(f"{metric}={value!r}")
    if metric_errors:
        errors.append(f"{label}: expected all core metrics to be 1.0, got {metric_errors}")

    empty_answers: list[str] = []
    missing_expected_sources: list[str] = []
    retrieval_without_citations: list[str] = []
    error_pattern_hits: list[dict[str, str]] = []
    generic_intro_hits: list[str] = []

    for case in cases:
        case_id = str(case.get("id"))
        prediction = predictions_by_id.get(case_id)
        if prediction is None:
            errors.append(f"{label}: missing prediction for {case_id}")
            continue

        answer = str(prediction.get("answer") or "")
        if not answer.strip():
            empty_answers.append(case_id)

        for pattern in FORBIDDEN_ERROR_PATTERNS:
            if pattern in answer:
                error_pattern_hits.append({"case_id": case_id, "pattern": pattern})

        for pattern in GENERIC_INTRO_PATTERNS:
            if pattern in answer:
                generic_intro_hits.append(case_id)
                break

        citations = prediction.get("citations", [])
        if not isinstance(citations, list):
            citations = []
        expected_sources = [str(item) for item in case.get("expected_source_substrings", [])]
        if expected_sources and not citations:
            retrieval_without_citations.append(case_id)
        citation_sources = " ".join(str(item.get("source", "")) for item in citations if isinstance(item, dict))
        for expected_source in expected_sources:
            if expected_source not in citation_sources:
                missing_expected_sources.append(f"{case_id}:{expected_source}")

    if empty_answers:
        errors.append(f"{label}: empty answers: {empty_answers}")
    if retrieval_without_citations:
        errors.append(f"{label}: retrieval cases without citations: {retrieval_without_citations}")
    if missing_expected_sources:
        errors.append(f"{label}: expected sources missing from citations: {missing_expected_sources}")
    if error_pattern_hits:
        errors.append(f"{label}: forbidden error patterns in answers: {error_pattern_hits}")
    if generic_intro_hits and strict_quality:
        errors.append(f"{label}: generic intro answers in strict quality bundle: {generic_intro_hits}")
    elif generic_intro_hits:
        warnings.append(
            f"{label}: generic intro answers found; treat this bundle as path smoke only: {generic_intro_hits}"
        )

    return {
        "label": label,
        "case_count": len(cases),
        "prediction_count": len(predictions),
        "details_count": len(details),
        "metrics": metrics,
        "strict_quality": strict_quality,
        "generic_intro_case_ids": generic_intro_hits,
        "errors": errors,
        "warnings": warnings,
        "status": "PASS" if not errors else "FAIL",
    }


def _check_report_command(path: Path) -> dict[str, Any]:
    text = _read_text(path)
    has_langchain = "--agent-backend langchain" in text
    has_local_model = "--response-mode local-model" in text
    return {
        "path": str(path),
        "exists": path.exists(),
        "has_langchain_backend_command": has_langchain,
        "has_local_model_command": has_local_model,
        "status": "PASS" if path.exists() and has_langchain and has_local_model else "FAIL",
    }


def _check_manual_review_link(manual_pack: Path, expected_prediction_path: str) -> dict[str, Any]:
    source_rows = 0
    total_rows = 0
    expected_normalized = expected_prediction_path.replace("/", "\\")
    with manual_pack.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        for row in reader:
            total_rows += 1
            actual = (row.get("source_prediction_file") or row.get("source_predictions") or "").replace("/", "\\")
            if actual == expected_normalized:
                source_rows += 1
    return {
        "manual_pack": str(manual_pack),
        "expected_prediction_path": expected_normalized,
        "total_rows": total_rows,
        "linked_rows": source_rows,
        "status": "PASS" if source_rows > 0 else "FAIL",
    }


def check(args: argparse.Namespace) -> dict[str, Any]:
    path_bundle = _check_eval_bundle(
        label="agent_dialogue_eval_v1_langchain_local_model",
        cases_path=Path(args.path_cases),
        predictions_path=Path(args.path_predictions),
        details_path=Path(args.path_details),
        metrics_path=Path(args.path_metrics),
        min_case_count=10,
        strict_quality=False,
    )
    quality_bundle = _check_eval_bundle(
        label="agent_dialogue_local_model_quality_v1_langchain_local_model",
        cases_path=Path(args.quality_cases),
        predictions_path=Path(args.quality_predictions),
        details_path=Path(args.quality_details),
        metrics_path=Path(args.quality_metrics),
        min_case_count=32,
        strict_quality=True,
    )
    smoke_report = _check_report_command(Path(args.smoke_report))
    full_eval_report = _check_report_command(Path(args.full_eval_report))
    manual_link = _check_manual_review_link(
        manual_pack=Path(args.manual_pack),
        expected_prediction_path=args.quality_predictions.replace("/", "\\"),
    )

    errors: list[str] = []
    warnings: list[str] = []
    for item in [path_bundle, quality_bundle, smoke_report, full_eval_report, manual_link]:
        if item["status"] != "PASS":
            errors.append(f"{item.get('label') or item.get('path') or item.get('manual_pack')}: status={item['status']}")
        errors.extend(item.get("errors", []))
        warnings.extend(item.get("warnings", []))

    return {
        "generated_date": date.today().isoformat(),
        "status": "PASS" if not errors else "FAIL",
        "path_smoke_bundle": path_bundle,
        "quality_bundle": quality_bundle,
        "smoke_report_command_check": smoke_report,
        "full_eval_report_command_check": full_eval_report,
        "manual_review_link": manual_link,
        "errors": errors,
        "warnings": warnings,
        "claim_boundary": {
            "can_claim": [
                "LangChain backend can invoke local-model response generation on recorded eval paths",
                "32-case local-model quality eval artifact passes current automated metrics",
                "manual review pack is linked to the 32-case LangChain local-model predictions",
            ],
            "cannot_claim": [
                "large-scale local-model answer quality is proven",
                "full 48-row independent human review is complete",
                "fresh clean-room local-model CUDA install is proven",
            ],
        },
    }


def _write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def _write_markdown(path: Path, payload: dict[str, Any]) -> None:
    lines = [
        "# LangChain Local-Model Gate",
        "",
        f"Generated date: {payload['generated_date']}",
        f"Status: `{payload['status']}`",
        "",
        "## Bundles",
        "",
        "| Bundle | Cases | Predictions | Details | Status | Strict Quality |",
        "| --- | --- | --- | --- | --- | --- |",
    ]
    for key in ["path_smoke_bundle", "quality_bundle"]:
        item = payload[key]
        lines.append(
            f"| `{item['label']}` | `{item['case_count']}` | `{item['prediction_count']}` | "
            f"`{item['details_count']}` | `{item['status']}` | `{item['strict_quality']}` |"
        )

    lines.extend(["", "## Command Reports", "", "| Report | Status |", "| --- | --- |"])
    for key in ["smoke_report_command_check", "full_eval_report_command_check"]:
        item = payload[key]
        lines.append(f"| `{item['path']}` | `{item['status']}` |")

    manual = payload["manual_review_link"]
    lines.extend(
        [
            "",
            "## Manual Review Link",
            "",
            f"- Manual pack: `{manual['manual_pack']}`",
            f"- Linked rows: `{manual['linked_rows']}` / `{manual['total_rows']}`",
            f"- Status: `{manual['status']}`",
            "",
            "## Errors",
            "",
        ]
    )
    lines.extend(f"- {error}" for error in payload["errors"]) if payload["errors"] else lines.append("- None")
    lines.extend(["", "## Warnings", ""])
    lines.extend(f"- {warning}" for warning in payload["warnings"]) if payload["warnings"] else lines.append("- None")
    lines.extend(["", "## Claim Boundary", "", "Can claim:", ""])
    lines.extend(f"- {item}" for item in payload["claim_boundary"]["can_claim"])
    lines.extend(["", "Cannot claim:", ""])
    lines.extend(f"- {item}" for item in payload["claim_boundary"]["cannot_claim"])
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    today = date.today().isoformat()
    parser.add_argument("--path-cases", default="data/eval/agent_dialogue_eval_v1.jsonl")
    parser.add_argument("--path-predictions", default="reports/agent_dialogue_eval_v1_langchain_local_model_predictions.jsonl")
    parser.add_argument("--path-details", default="reports/agent_dialogue_eval_v1_langchain_local_model_details.jsonl")
    parser.add_argument("--path-metrics", default="reports/agent_dialogue_eval_v1_langchain_local_model_report.csv")
    parser.add_argument("--quality-cases", default="data/eval/agent_dialogue_local_model_quality_v1.jsonl")
    parser.add_argument(
        "--quality-predictions",
        default="reports/agent_dialogue_local_model_quality_v1_langchain_local_model_predictions.jsonl",
    )
    parser.add_argument(
        "--quality-details",
        default="reports/agent_dialogue_local_model_quality_v1_langchain_local_model_details.jsonl",
    )
    parser.add_argument(
        "--quality-metrics",
        default="reports/agent_dialogue_local_model_quality_v1_langchain_local_model_report.csv",
    )
    parser.add_argument("--smoke-report", default="reports/langchain_local_model_smoke_2026-05-05.md")
    parser.add_argument("--full-eval-report", default="reports/langchain_local_model_full_eval_2026-05-05.md")
    parser.add_argument("--manual-pack", default="reports/manual_quality_review_pack_v1.csv")
    parser.add_argument("--report-out", default=f"reports/langchain_local_model_gate_{today}.md")
    parser.add_argument("--json-out", default=f"reports/langchain_local_model_gate_{today}.json")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    payload = check(args)
    _write_json(Path(args.json_out), payload)
    _write_markdown(Path(args.report_out), payload)
    print(f"status: {payload['status']}")
    if payload["warnings"]:
        print("warnings:")
        for warning in payload["warnings"]:
            print(f"- {warning}")
    if payload["errors"]:
        print("errors:")
        for error in payload["errors"]:
            print(f"- {error}")
        raise SystemExit(1)


if __name__ == "__main__":
    main()
