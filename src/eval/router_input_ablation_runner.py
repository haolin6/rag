from __future__ import annotations

import argparse
import csv
import json
from collections import Counter
from dataclasses import replace
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from src.eval.aligned_router_eval_dataset import (
    DOMAIN_SET_ID,
    TRACK,
    load_jsonl,
    normalize_router_case,
    repo_path,
    validate_router_cases,
    write_json,
    write_jsonl,
)
from src.eval.aligned_router_eval_runner import (
    _augment_details,
    _dataset_composition,
    _failure_slices,
    _git_sha,
    _load_engine,
    _prediction_for_case,
    _relative,
    _score_rows,
    _write_run_outputs,
)
from src.eval.domain_router_eval_runner import compute_metrics as compute_router_metrics
from src.runtime.config_loader import REPO_ROOT, RuntimeConfig, load_runtime_config


DEFAULT_OUTPUT_DIR = REPO_ROOT / "reports" / "experiments" / "optimization" / "router_input_ablation_v1"
INPUT_VARIANTS = (
    "current_runtime_input",
    "query_only",
    "last_user_plus_query",
    "recent_2_turns_plus_query",
    "recent_4_messages_plus_query",
    "rule_resolved_query",
)
SUMMARY_METRICS = {
    "aligned_domain_accuracy",
    "aligned_top2_recall",
    "aligned_fallback_abstain_rate",
    "aligned_cross_domain_misroute_rate",
    "aligned_context_domain_accuracy",
    "aligned_boundary_fallback_accuracy",
}


def _utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def _write_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if not rows:
        path.write_text("", encoding="utf-8")
        return
    keys = sorted({key for row in rows for key in row})
    preferred = [
        "variant",
        "run_id",
        "case_category",
        "case_count",
        "accuracy",
        *sorted(SUMMARY_METRICS),
    ]
    fieldnames = [key for key in preferred if key in keys]
    fieldnames.extend(key for key in keys if key not in set(fieldnames))
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def _metric_index(report: dict[str, Any]) -> dict[str, float]:
    return {str(row["metric_name"]): float(row["value"]) for row in report.get("metrics", [])}


def _last_user_messages(dialog_history: list[str], count: int) -> list[str]:
    users = [item for item in dialog_history if item.strip().lower().startswith("user:")]
    return users[-count:]


def _needs_rule_resolution(query: str) -> bool:
    lowered = query.lower()
    terms = [term for term in lowered.replace("?", " ").replace(".", " ").split() if term]
    pronoun_markers = {
        "it",
        "this",
        "that",
        "those",
        "these",
        "they",
        "then",
        "there",
        "one",
        "case",
        "what",
        "how",
        "and",
    }
    return len(terms) <= 8 or any(marker in terms for marker in pronoun_markers)


def build_router_input(case: dict[str, Any], variant: str) -> str:
    if variant not in INPUT_VARIANTS:
        raise ValueError(f"Unsupported router input variant: {variant}")
    query = str(case.get("query", "")).strip()
    dialog_history = [str(item).strip() for item in case.get("dialog_history", []) if str(item).strip()]

    if variant == "current_runtime_input":
        return "\n".join(item for item in [query, *dialog_history] if item)
    if variant == "query_only":
        return query
    if variant == "last_user_plus_query":
        messages = [*_last_user_messages(dialog_history, 1), query]
        return "\n".join(item for item in messages if item)
    if variant == "recent_2_turns_plus_query":
        messages = [*_last_user_messages(dialog_history, 2), query]
        return "\n".join(item for item in messages if item)
    if variant == "recent_4_messages_plus_query":
        messages = [*dialog_history[-4:], query]
        return "\n".join(item for item in messages if item)
    if variant == "rule_resolved_query":
        if _needs_rule_resolution(query):
            messages = [*_last_user_messages(dialog_history, 1), query]
            return "\n".join(item for item in messages if item)
        return query
    raise ValueError(f"Unsupported router input variant: {variant}")


def _fixed_router_config(config: RuntimeConfig) -> RuntimeConfig:
    return replace(
        config,
        router_backend="keyword_tfidf",
        router_embedding_backend="tfidf",
        router_sentence_transformer_model="",
    )


def _normalized_for_variant(cases: list[dict[str, Any]], variant: str) -> list[dict[str, Any]]:
    normalized_cases: list[dict[str, Any]] = []
    for case in cases:
        normalized = normalize_router_case(case)
        normalized["query"] = build_router_input(case, variant)
        normalized["dialog_history"] = []
        normalized["router_input_variant"] = variant
        normalized["original_query"] = case.get("query", "")
        normalized_cases.append(normalized)
    return normalized_cases


def _add_input_metadata(
    details: list[dict[str, Any]],
    normalized_cases: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    case_index = {str(row["id"]): row for row in normalized_cases}
    output: list[dict[str, Any]] = []
    for row in details:
        normalized = case_index[str(row["id"])]
        next_row = dict(row)
        next_row["router_input_variant"] = normalized.get("router_input_variant", "")
        next_row["router_input_text"] = normalized.get("query", "")
        next_row["original_query"] = normalized.get("original_query", "")
        output.append(next_row)
    return output


def _run_variant(
    *,
    cases: list[dict[str, Any]],
    cases_path: Path,
    output_dir: Path,
    runtime_config_path: Path,
    runtime_config: RuntimeConfig,
    run_id: str,
    variant: str,
) -> dict[str, Any]:
    normalized_cases = _normalized_for_variant(cases, variant)
    engine = _load_engine(runtime_config)
    predictions: list[dict[str, Any]] = []
    traces: list[dict[str, Any]] = []
    for case, normalized in zip(cases, normalized_cases, strict=True):
        prediction, trace = _prediction_for_case(
            run_id=run_id,
            case=case,
            normalized=normalized,
            engine=engine,
        )
        prediction["runtime"].update(
            {
                "runtime_profile": "doc2dial_aligned_router_input_ablation_v1",
                "domain_config_dir": _relative(runtime_config.domain_config_dir),
                "embedding_backend": runtime_config.embedding_backend,
                "router_backend": runtime_config.router_backend,
                "router_embedding_backend": runtime_config.router_embedding_backend,
                "router_sentence_transformer_model": runtime_config.router_sentence_transformer_model,
                "router_input_variant": variant,
                "response_mode": runtime_config.response_mode,
                "rerank_backend": runtime_config.rerank_backend,
                "agent_backend": runtime_config.agent_backend,
            }
        )
        predictions.append(prediction)
        traces.append(trace)

    raw_details, metrics = compute_router_metrics(
        normalized_cases,
        predictions,
        confidence_threshold=runtime_config.router_confidence_threshold,
    )
    details = _add_input_metadata(_augment_details(raw_details, normalized_cases), normalized_cases)
    scores = _score_rows(run_id=run_id, details=details)
    return _write_run_outputs(
        run_id=run_id,
        result_type="diagnostic",
        cases_path=cases_path,
        output_dir=output_dir,
        runtime_config_path=runtime_config_path,
        runtime_config=runtime_config,
        cases=cases,
        predictions=predictions,
        traces=traces,
        details=details,
        scores=scores,
        metrics=metrics,
    )


def _bucket_rows(variant: str, report: dict[str, Any], details_path: Path) -> list[dict[str, Any]]:
    rows = [
        json.loads(line)
        for line in details_path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    output: list[dict[str, Any]] = []
    for category, count in sorted(Counter(str(row.get("case_category", "")) for row in rows).items()):
        selected = [row for row in rows if str(row.get("case_category", "")) == category]
        correct = sum(1 for row in selected if row.get("domain_ok"))
        output.append(
            {
                "variant": variant,
                "case_category": category,
                "case_count": count,
                "correct_count": correct,
                "accuracy": round(correct / count, 6) if count else 0.0,
            }
        )
    return output


def _history_delta_rows(
    *,
    baseline_details_path: Path,
    variant_details: dict[str, Path],
    helpful: bool,
) -> list[dict[str, Any]]:
    baseline_rows = {
        row["case_id"]: row
        for row in (
            json.loads(line)
            for line in baseline_details_path.read_text(encoding="utf-8").splitlines()
            if line.strip()
        )
    }
    output: list[dict[str, Any]] = []
    for variant, path in variant_details.items():
        if variant == "query_only":
            continue
        for line in path.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            row = json.loads(line)
            base = baseline_rows[row["case_id"]]
            base_ok = bool(base.get("domain_ok"))
            variant_ok = bool(row.get("domain_ok"))
            if helpful and (base_ok or not variant_ok):
                continue
            if not helpful and (not base_ok or variant_ok):
                continue
            output.append(
                {
                    "case_id": row["case_id"],
                    "variant": variant,
                    "case_category": row.get("case_category", ""),
                    "expected_domain": row.get("expected_domain", ""),
                    "baseline_predicted_domain": base.get("predicted_domain", ""),
                    "variant_predicted_domain": row.get("predicted_domain", ""),
                    "baseline_top2": base.get("predicted_top2_domains", []),
                    "variant_top2": row.get("predicted_top2_domains", []),
                    "original_query": row.get("original_query", ""),
                    "router_input_text": row.get("router_input_text", ""),
                }
            )
    return output


def _aggregate_metric_rows(
    *,
    reports: dict[str, dict[str, Any]],
    comparison_path: Path,
) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for variant, report in reports.items():
        for metric in report.get("metrics", []) or []:
            metric_name = str(metric.get("metric_name", ""))
            if metric_name not in SUMMARY_METRICS:
                continue
            rows.append(
                {
                    "layer": "E1 Router",
                    "metric_name": f"{variant}.{metric_name}",
                    "value": float(metric.get("value", 0.0)),
                    "metric_type": metric.get("metric_type", "diagnostic"),
                    "gate_status": metric.get("gate_status", "not_configured"),
                    "threshold": metric.get("threshold"),
                    "blocking_level": metric.get("blocking_level", "info"),
                    "owner_layer": "router",
                    "source_path": _relative(comparison_path),
                    "notes": f"Router input variant={variant}; fixed router_backend=keyword_tfidf",
                }
            )
    return rows


def _aggregate_failure_slices(
    reports: dict[str, dict[str, Any]],
    output_dir: Path,
) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for variant, report in reports.items():
        for item in report.get("failure_slices", []) or []:
            rows.append(
                {
                    "failure_tag": f"{variant}.{item.get('failure_tag', '')}",
                    "count": item.get("count", 0),
                    "primary_failure_layer": "router",
                    "contributing_layers": ["router"],
                    "owner_layer": "router",
                    "fix_route": item.get("fix_route", "router_input_or_profile_update"),
                    "source_path": _relative(output_dir / variant / "details.jsonl"),
                }
            )
    return rows


def _write_aggregate_report(
    *,
    output_dir: Path,
    run_id: str,
    cases_path: Path,
    runtime_config_path: Path,
    cases: list[dict[str, Any]],
    variants: list[str],
    reports: dict[str, dict[str, Any]],
    comparison_rows: list[dict[str, Any]],
    bucket_rows: list[dict[str, Any]],
    helpful_rows: list[dict[str, Any]],
    harmful_rows: list[dict[str, Any]],
) -> dict[str, Any]:
    output_dir.mkdir(parents=True, exist_ok=True)
    comparison_path = output_dir / "comparison.csv"
    bucket_path = output_dir / "bucket_comparison.csv"
    helpful_path = output_dir / "history_helpful_cases.jsonl"
    harmful_path = output_dir / "history_harmful_cases.jsonl"
    report_path = output_dir / "report.json"
    manifest_path = output_dir / "manifest.json"

    _write_csv(comparison_path, comparison_rows)
    _write_csv(bucket_path, bucket_rows)
    write_jsonl(helpful_path, helpful_rows)
    write_jsonl(harmful_path, harmful_rows)

    manifest = {
        "schema_version": "eval_run_manifest_v1",
        "run_id": run_id,
        "created_at": _utc_now(),
        "result_type": "formal",
        "git_sha": _git_sha(),
        "track": TRACK,
        "domain_set_id": DOMAIN_SET_ID,
        "runtime_profile": "doc2dial_aligned_router_input_ablation_v1",
        "domain_config_dir": reports[variants[0]].get("domain_config_dir", ""),
        "runtime_backend": "native",
        "agent_backend": "native",
        "response_mode": "template",
        "embedding_backend": "tfidf",
        "router_backend": "keyword_tfidf",
        "router_embedding_backend": "tfidf",
        "reranker_backend": "not_applicable",
        "case_set_id": cases_path.stem,
        "case_source_path": _relative(cases_path),
        "split": "dev",
        "case_count": len(cases),
        "variants": variants,
        "output_paths": {
            "comparison": _relative(comparison_path),
            "bucket_comparison": _relative(bucket_path),
            "history_helpful_cases": _relative(helpful_path),
            "history_harmful_cases": _relative(harmful_path),
            "report": _relative(report_path),
            "variant_reports": {
                variant: _relative(output_dir / variant / "report.json") for variant in variants
            },
        },
        "notes": {
            "runtime_config_path": _relative(runtime_config_path),
            "fixed_router_backend": "keyword_tfidf",
            "fixed_router_embedding_backend": "tfidf",
            "individual_variant_reports_are_diagnostic": True,
            "retrieval_used": False,
            "generation_used": False,
            "default_runtime_changed": False,
        },
    }
    write_json(manifest_path, manifest)

    report = {
        "schema_version": "eval_report_v1",
        "report_id": f"{run_id}_report",
        "run_id": run_id,
        "created_at": _utc_now(),
        "result_type": "formal",
        "track": TRACK,
        "domain_set_id": DOMAIN_SET_ID,
        "runtime_profile": "doc2dial_aligned_router_input_ablation_v1",
        "domain_config_dir": manifest["domain_config_dir"],
        "case_set_id": cases_path.stem,
        "case_source_path": _relative(cases_path),
        "prediction_path": "variant_specific",
        "trace_path": "variant_specific",
        "score_path": "variant_specific",
        "details_path": "variant_specific",
        "report_source_path": _relative(report_path),
        "dataset_composition": _dataset_composition(cases),
        "metrics": _aggregate_metric_rows(reports=reports, comparison_path=comparison_path),
        "failure_slices": _aggregate_failure_slices(reports, output_dir),
        "claim_boundary": {
            "allowed_claims": [
                "Router input variants were compared on the same D01 aligned router dev set.",
                "All variants used fixed keyword_tfidf router backend and TF-IDF router profiles.",
                "Metrics describe domain/fallback routing only.",
            ],
            "disallowed_claims": [
                "Retrieval quality improved.",
                "Generation quality improved.",
                "Default runtime router input changed.",
            ],
        },
        "ingestion": {
            "ingestion_status": "ready_for_scorecard_ingestion",
            "scorecard_namespace": "aligned_main",
            "required_fields_present": True,
            "rejection_reasons": [],
        },
    }
    write_json(report_path, report)
    return report


def run_router_input_ablation(
    *,
    cases_path: Path,
    runtime_config_path: Path,
    output_dir: Path,
    run_id: str,
    variants: list[str],
    validation_profile: str | None = "formal",
) -> dict[str, Any]:
    unknown = sorted(set(variants) - set(INPUT_VARIANTS))
    if unknown:
        raise ValueError(f"Unsupported router input variants: {unknown}")
    cases = load_jsonl(cases_path)
    validation_errors, _ = validate_router_cases(cases, profile=validation_profile)
    if validation_errors:
        raise ValueError("Input cases failed validation:\n" + "\n".join(validation_errors))

    runtime_config = _fixed_router_config(load_runtime_config(runtime_config_path))
    reports: dict[str, dict[str, Any]] = {}
    comparison_rows: list[dict[str, Any]] = []
    bucket_comparison_rows: list[dict[str, Any]] = []
    detail_paths: dict[str, Path] = {}

    for variant in variants:
        variant_run_id = f"{run_id}_{variant}"
        report = _run_variant(
            cases=cases,
            cases_path=cases_path,
            output_dir=output_dir / variant,
            runtime_config_path=runtime_config_path,
            runtime_config=runtime_config,
            run_id=variant_run_id,
            variant=variant,
        )
        reports[variant] = report
        detail_path = output_dir / variant / "details.jsonl"
        detail_paths[variant] = detail_path
        values = _metric_index(report)
        comparison_rows.append(
            {
                "variant": variant,
                "run_id": variant_run_id,
                **{metric: round(values.get(metric, 0.0), 6) for metric in sorted(SUMMARY_METRICS)},
            }
        )
        bucket_comparison_rows.extend(_bucket_rows(variant, report, detail_path))

    helpful_rows = _history_delta_rows(
        baseline_details_path=detail_paths["current_runtime_input"],
        variant_details=detail_paths,
        helpful=True,
    )
    harmful_rows = _history_delta_rows(
        baseline_details_path=detail_paths["current_runtime_input"],
        variant_details=detail_paths,
        helpful=False,
    )

    return _write_aggregate_report(
        output_dir=output_dir,
        run_id=run_id,
        cases_path=cases_path,
        runtime_config_path=runtime_config_path,
        cases=cases,
        variants=variants,
        reports=reports,
        comparison_rows=comparison_rows,
        bucket_rows=bucket_comparison_rows,
        helpful_rows=helpful_rows,
        harmful_rows=harmful_rows,
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="Run O02 router input construction ablation.")
    parser.add_argument("--cases", default="data/eval/aligned_router_eval_dev_v1.jsonl")
    parser.add_argument("--runtime-config", default="configs/runtime/doc2dial_aligned.yaml")
    parser.add_argument("--output-dir", default=str(DEFAULT_OUTPUT_DIR))
    parser.add_argument("--run-id", default="router_input_ablation_v1")
    parser.add_argument("--variants", nargs="+", default=list(INPUT_VARIANTS), choices=list(INPUT_VARIANTS))
    parser.add_argument("--validation-profile", choices=["smoke", "formal", "none"], default="formal")
    args = parser.parse_args()

    validation_profile = None if args.validation_profile == "none" else args.validation_profile
    report = run_router_input_ablation(
        cases_path=repo_path(args.cases),
        runtime_config_path=repo_path(args.runtime_config),
        output_dir=repo_path(args.output_dir),
        run_id=args.run_id,
        variants=list(args.variants),
        validation_profile=validation_profile,
    )
    preview = {
        row["metric_name"]: row["value"]
        for row in report["metrics"]
        if row["metric_name"].endswith(".aligned_domain_accuracy")
        or row["metric_name"].endswith(".aligned_context_domain_accuracy")
    }
    print(json.dumps({"report": report["report_source_path"], "metrics": preview}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
