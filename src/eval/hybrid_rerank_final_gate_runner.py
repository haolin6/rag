from __future__ import annotations

import argparse
import csv
import json
import math
from collections import Counter
from pathlib import Path
from typing import Any

import yaml

from src.eval.aligned_runtime_retrieval_runner import run_aligned_runtime_retrieval
from src.eval.chunk_index_candidate_depth_ablation_runner import prepare_depth_runtime_config
from src.eval.doc2dial_gold_utils import load_jsonl
from src.runtime.config_loader import REPO_ROOT


TRACK = "doc2dial_aligned_runtime"
DOMAIN_SET_ID = "doc2dial_aligned_v1"
DEFAULT_CASES = REPO_ROOT / "data" / "eval" / "doc2dial_gold_retrieval_validation_v1.jsonl"
DEFAULT_BASE_RUNTIME = REPO_ROOT / "configs" / "runtime" / "doc2dial_aligned.yaml"
DEFAULT_OPT_ROUTER_RUNTIME = (
    REPO_ROOT
    / "reports"
    / "experiments"
    / "optimization"
    / "router_tuning_v1"
    / "candidate_configs"
    / "alias_expansion"
    / "runtime.yaml"
)
DEFAULT_OUTPUT_DIR = REPO_ROOT / "reports" / "experiments" / "optimization" / "hybrid_rerank_gate_v1"
DEFAULT_FINAL_DIR = REPO_ROOT / "reports" / "experiments" / "optimization" / "final_router_retrieval_v1"
FINAL_VARIANTS = (
    "baseline_router_baseline_retriever",
    "optimized_router_baseline_retriever",
    "baseline_router_optimized_retriever",
    "optimized_router_optimized_retriever",
    "optimized_router_tfidf_top100_lexical_reranker",
    "optimized_router_hybrid_top50",
    "optimized_router_hybrid_top50_lexical_reranker",
)


def _utc_now() -> str:
    from datetime import datetime, timezone

    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def repo_path(path: str | Path) -> Path:
    candidate = Path(path)
    return candidate if candidate.is_absolute() else REPO_ROOT / candidate


def _relative(path: Path) -> str:
    try:
        return str(path.resolve().relative_to(REPO_ROOT.resolve())).replace("\\", "/")
    except ValueError:
        return str(path)


def _load_yaml(path: Path) -> dict[str, Any]:
    return yaml.safe_load(path.read_text(encoding="utf-8")) or {}


def _dump_yaml(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(yaml.safe_dump(payload, allow_unicode=True, sort_keys=False), encoding="utf-8")


def _write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True), encoding="utf-8")


def _write_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if not rows:
        path.write_text("", encoding="utf-8")
        return
    keys = sorted({key for row in rows for key in row})
    preferred = [
        "variant",
        "selected_default",
        "selected_optional",
        "router_profile",
        "retriever_profile",
        "reranker_profile",
        "aligned_runtime_span_hit_at_20",
        "oracle_span_hit_at_20",
        "route_accuracy",
        "span_hit_at_20_given_route_correct",
        "routed_minus_oracle_gap",
        "span_mrr",
        "p95_latency_ms",
        "failure_router",
        "failure_retriever",
        "selection_notes",
    ]
    fieldnames = [key for key in preferred if key in keys]
    fieldnames.extend(key for key in keys if key not in set(fieldnames))
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def _metric_index(report: dict[str, Any]) -> dict[str, float]:
    return {str(row["metric_name"]): float(row["value"]) for row in report.get("metrics", [])}


def _read_jsonl(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def _p95(values: list[float]) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    index = (len(ordered) - 1) * 0.95
    lower = math.floor(index)
    upper = math.ceil(index)
    if lower == upper:
        return round(ordered[lower], 6)
    weight = index - lower
    return round(ordered[lower] * (1 - weight) + ordered[upper] * weight, 6)


def _with_reranker(runtime_path: Path, output_path: Path, rerank_backend: str) -> Path:
    payload = _load_yaml(runtime_path)
    payload["rerank_backend"] = rerank_backend
    payload["cross_encoder_top_n"] = 10
    _dump_yaml(output_path, payload)
    return output_path


def _prepare_variant_runtime(
    *,
    variant: str,
    base_runtime_path: Path,
    opt_router_runtime_path: Path,
    output_dir: Path,
) -> tuple[Path, str | None, int, str, str, str]:
    config_dir = output_dir / "candidate_configs"
    if variant == "baseline_router_baseline_retriever":
        return base_runtime_path, "tfidf", 20, "baseline", "tfidf_top20", "none"
    if variant == "optimized_router_baseline_retriever":
        return opt_router_runtime_path, "tfidf", 20, "alias_expansion", "tfidf_top20", "none"
    if variant == "baseline_router_optimized_retriever":
        runtime = prepare_depth_runtime_config(
            variant="tfidf_top100",
            base_runtime_config_path=base_runtime_path,
            output_dir=config_dir / variant,
        )
        return runtime, None, 20, "baseline", "tfidf_top100_final_top20", "none"
    if variant == "optimized_router_optimized_retriever":
        runtime = prepare_depth_runtime_config(
            variant="tfidf_top100",
            base_runtime_config_path=opt_router_runtime_path,
            output_dir=config_dir / variant,
        )
        return runtime, None, 20, "alias_expansion", "tfidf_top100_final_top20", "none"
    if variant == "optimized_router_tfidf_top100_lexical_reranker":
        runtime = prepare_depth_runtime_config(
            variant="tfidf_top100",
            base_runtime_config_path=opt_router_runtime_path,
            output_dir=config_dir / variant,
        )
        runtime = _with_reranker(runtime, runtime.parent / "runtime_lexical.yaml", "lexical")
        return runtime, None, 20, "alias_expansion", "tfidf_top100_final_top20", "lexical"
    if variant == "optimized_router_hybrid_top50":
        runtime = prepare_depth_runtime_config(
            variant="hybrid_candidate_union_top50",
            base_runtime_config_path=opt_router_runtime_path,
            output_dir=config_dir / variant,
        )
        return runtime, "hybrid_rrf", 20, "alias_expansion", "hybrid_top50_final_top20", "none"
    if variant == "optimized_router_hybrid_top50_lexical_reranker":
        runtime = prepare_depth_runtime_config(
            variant="hybrid_candidate_union_top50",
            base_runtime_config_path=opt_router_runtime_path,
            output_dir=config_dir / variant,
        )
        runtime = _with_reranker(runtime, runtime.parent / "runtime_lexical.yaml", "lexical")
        return runtime, "hybrid_rrf", 20, "alias_expansion", "hybrid_top50_final_top20", "lexical"
    raise ValueError(f"Unsupported O08 variant: {variant}")


def _row_from_report(
    *,
    variant: str,
    report: dict[str, Any],
    variant_dir: Path,
    router_profile: str,
    retriever_profile: str,
    reranker_profile: str,
    runtime_config_path: Path,
) -> dict[str, Any]:
    metrics = _metric_index(report)
    details = _read_jsonl(variant_dir / "details.jsonl")
    failures = _read_jsonl(variant_dir / "failure_attribution.jsonl")
    layer_counts = Counter(str(row.get("primary_failure_layer", "")) for row in failures)
    return {
        "variant": variant,
        "router_profile": router_profile,
        "retriever_profile": retriever_profile,
        "reranker_profile": reranker_profile,
        "runtime_config_path": _relative(runtime_config_path),
        "aligned_runtime_span_hit_at_20": round(metrics.get("aligned_runtime_span_hit_at_20", 0.0), 6),
        "oracle_span_hit_at_20": round(metrics.get("oracle_span_hit_at_20", 0.0), 6),
        "route_accuracy": round(metrics.get("route_accuracy", 0.0), 6),
        "span_hit_at_20_given_route_correct": round(metrics.get("span_hit_at_20_given_route_correct", 0.0), 6),
        "routed_minus_oracle_gap": round(metrics.get("routed_minus_oracle_gap", 0.0), 6),
        "span_mrr": round(metrics.get("span_mrr", 0.0), 6),
        "gold_chunk_coverage_rate": round(metrics.get("gold_chunk_coverage_rate", 0.0), 6),
        "p95_latency_ms": _p95([float(row.get("latency_ms", 0.0) or 0.0) for row in details]),
        "failure_router": layer_counts.get("router", 0),
        "failure_retriever": layer_counts.get("retriever", 0),
        "details_path": _relative(variant_dir / "details.jsonl"),
        "failure_attribution_path": _relative(variant_dir / "failure_attribution.jsonl"),
    }


def _passes_final_gate(row: dict[str, Any], baseline: dict[str, Any]) -> bool:
    return (
        float(row["aligned_runtime_span_hit_at_20"]) > 0.530854
        and float(row["oracle_span_hit_at_20"]) >= 0.676247
        and float(row["route_accuracy"]) >= 0.78191
        and float(row["gold_chunk_coverage_rate"]) >= float(baseline["gold_chunk_coverage_rate"])
        and float(row["routed_minus_oracle_gap"]) <= float(baseline["routed_minus_oracle_gap"]) + 0.02
    )


def _select(rows_by_variant: dict[str, dict[str, Any]]) -> tuple[dict[str, Any], dict[str, Any] | None]:
    baseline = rows_by_variant["baseline_router_baseline_retriever"]
    eligible = [
        row
        for name, row in rows_by_variant.items()
        if name != "baseline_router_baseline_retriever" and _passes_final_gate(row, baseline)
    ]
    default_eligible = [row for row in eligible if row["reranker_profile"] == "none"]
    selected_default = max(
        default_eligible or eligible or [baseline],
        key=lambda row: (
            float(row["aligned_runtime_span_hit_at_20"]),
            float(row["span_mrr"]),
            -float(row["p95_latency_ms"]),
        ),
    )
    optional = [
        row
        for row in eligible
        if row["variant"] != selected_default["variant"]
        if row["reranker_profile"] != "none"
        and float(row["aligned_runtime_span_hit_at_20"]) >= float(selected_default["aligned_runtime_span_hit_at_20"])
        and float(row["span_mrr"]) > float(selected_default["span_mrr"])
    ]
    selected_optional = max(optional, key=lambda row: (float(row["span_mrr"]), -float(row["p95_latency_ms"]))) if optional else None
    return selected_default, selected_optional


def _aggregate_metric_rows(rows: list[dict[str, Any]], comparison_path: Path) -> list[dict[str, Any]]:
    metrics: list[dict[str, Any]] = []
    for row in rows:
        variant = str(row["variant"])
        for metric in (
            "aligned_runtime_span_hit_at_20",
            "oracle_span_hit_at_20",
            "route_accuracy",
            "span_hit_at_20_given_route_correct",
            "span_mrr",
            "p95_latency_ms",
        ):
            metrics.append(
                {
                    "layer": "E2 Retrieval",
                    "metric_name": f"{variant}.{metric}",
                    "value": float(row.get(metric, 0.0)),
                    "metric_type": "gate"
                    if metric in {"aligned_runtime_span_hit_at_20", "oracle_span_hit_at_20", "route_accuracy"}
                    else "diagnostic",
                    "gate_status": "not_configured",
                    "threshold": None,
                    "blocking_level": "warning"
                    if metric in {"aligned_runtime_span_hit_at_20", "oracle_span_hit_at_20", "route_accuracy"}
                    else "info",
                    "owner_layer": "retrieval",
                    "source_path": _relative(comparison_path),
                    "notes": "O08 final router/retrieval gate; optional reranker is not default unless selected.",
                }
            )
    return metrics


def _dataset_composition(cases: list[dict[str, Any]]) -> dict[str, Any]:
    return {
        "case_count": len(cases),
        "domains": dict(sorted(Counter(str(row.get("domain", "")) for row in cases).items())),
        "splits": dict(sorted(Counter(str(row.get("split", "")) for row in cases).items())),
        "construction_methods": {"dataset_native": len(cases)},
        "label_strengths": {"gold_span": len(cases)},
        "class_distribution": dict(sorted(Counter(str(row.get("case_category", "")) for row in cases).items())),
        "heldout_or_hidden_involved": False,
    }


def run_hybrid_rerank_final_gate(
    *,
    cases_path: Path,
    base_runtime_path: Path,
    opt_router_runtime_path: Path,
    output_dir: Path,
    final_dir: Path,
    run_id: str,
    variants: list[str],
    limit: int | None = None,
) -> dict[str, Any]:
    unknown = sorted(set(variants) - set(FINAL_VARIANTS))
    if unknown:
        raise ValueError(f"Unsupported O08 variants: {unknown}")
    rows_by_variant: dict[str, dict[str, Any]] = {}
    for variant in variants:
        runtime_path, retrieval_variant, top_k, router_profile, retriever_profile, reranker_profile = _prepare_variant_runtime(
            variant=variant,
            base_runtime_path=base_runtime_path,
            opt_router_runtime_path=opt_router_runtime_path,
            output_dir=output_dir,
        )
        variant_dir = output_dir / "runtime_variants" / variant
        report = run_aligned_runtime_retrieval(
            cases_path=cases_path,
            runtime_config_path=runtime_path,
            output_dir=variant_dir,
            run_id=f"{run_id}_{variant}",
            top_k=top_k,
            limit=limit,
            retrieval_variant=retrieval_variant,
            result_type="diagnostic",
        )
        rows_by_variant[variant] = _row_from_report(
            variant=variant,
            report=report,
            variant_dir=variant_dir,
            router_profile=router_profile,
            retriever_profile=retriever_profile,
            reranker_profile=reranker_profile,
            runtime_config_path=runtime_path,
        )

    selected_default, selected_optional = _select(rows_by_variant)
    rows = [rows_by_variant[variant] for variant in variants]
    for row in rows:
        row["selected_default"] = row["variant"] == selected_default["variant"]
        row["selected_optional"] = bool(selected_optional and row["variant"] == selected_optional["variant"])
        row["selection_notes"] = (
            "selected default"
            if row["selected_default"]
            else "selected optional reranker" if row["selected_optional"] else ""
        )

    output_dir.mkdir(parents=True, exist_ok=True)
    final_dir.mkdir(parents=True, exist_ok=True)
    comparison_path = output_dir / "comparison.csv"
    latency_path = output_dir / "latency_comparison.csv"
    rerank_path = output_dir / "rerank_tradeoff.csv"
    report_path = output_dir / "report.json"
    manifest_path = output_dir / "manifest.json"
    _write_csv(comparison_path, rows)
    _write_csv(latency_path, [{"variant": row["variant"], "p95_latency_ms": row["p95_latency_ms"]} for row in rows])
    _write_csv(
        rerank_path,
        [row for row in rows if row["reranker_profile"] != "none" or row["variant"] == selected_default["variant"]],
    )

    selected_variant_dir = output_dir / "runtime_variants" / selected_default["variant"]
    final_comparison = final_dir / "comparison.csv"
    final_failure = final_dir / "failure_attribution.jsonl"
    final_report_path = final_dir / "report.json"
    final_manifest_path = final_dir / "manifest.json"
    _write_csv(final_comparison, [selected_default])
    final_failure.write_text((selected_variant_dir / "failure_attribution.jsonl").read_text(encoding="utf-8"), encoding="utf-8")

    cases = load_jsonl(cases_path)
    selected_payload = {
        "selected_router": selected_default["router_profile"],
        "selected_retriever": selected_default["retriever_profile"],
        "selected_reranker": selected_default["reranker_profile"],
        "default_profile_change": False,
        "optional_profile_change": bool(selected_optional),
        "optional_variant": selected_optional["variant"] if selected_optional else "",
        "final_report": _relative(final_report_path),
        "interview_claim_boundary": {
            "can_claim": [
                "Layered router and retrieval diagnosis, optimization, and recomposition were evaluated.",
                "Final selected profile is an eval candidate, not a committed production default.",
            ],
            "cannot_claim": [
                "Optional reranker is default unless separately enabled and validated.",
                "Generation quality improved.",
            ],
        },
    }
    report = {
        "schema_version": "eval_report_v1",
        "report_id": f"{run_id}_report",
        "run_id": run_id,
        "created_at": _utc_now(),
        "result_type": "formal",
        "track": TRACK,
        "domain_set_id": DOMAIN_SET_ID,
        "runtime_profile": "doc2dial_aligned_hybrid_rerank_final_gate_v1",
        "domain_config_dir": "candidate_specific",
        "case_set_id": cases_path.stem,
        "case_source_path": _relative(cases_path),
        "prediction_path": "variant_specific",
        "trace_path": "not_applicable",
        "score_path": "variant_specific",
        "details_path": "variant_specific",
        "report_source_path": _relative(report_path),
        "dataset_composition": _dataset_composition(cases if limit is None else cases[:limit]),
        "metrics": _aggregate_metric_rows(rows, comparison_path),
        "selected_final_profile": selected_payload,
        "failure_slices": [],
        "claim_boundary": selected_payload["interview_claim_boundary"],
        "ingestion": {
            "ingestion_status": "ready_for_scorecard_ingestion",
            "scorecard_namespace": "aligned_main",
            "required_fields_present": True,
            "rejection_reasons": [],
        },
    }
    _write_json(report_path, report)
    _write_json(manifest_path, {"schema_version": "eval_run_manifest_v1", "run_id": run_id, "selected": selected_payload})

    final_report = dict(report)
    final_report["report_id"] = f"{run_id}_final_report"
    final_report["run_id"] = f"{run_id}_final"
    final_report["runtime_profile"] = "doc2dial_aligned_final_router_retrieval_v1"
    final_report["report_source_path"] = _relative(final_report_path)
    final_report["metrics"] = _aggregate_metric_rows([selected_default], final_comparison)
    final_report["selected_final_profile"] = selected_payload
    _write_json(final_report_path, final_report)
    _write_json(final_manifest_path, {"schema_version": "eval_run_manifest_v1", "run_id": f"{run_id}_final", "selected": selected_payload})
    return final_report


def main() -> None:
    parser = argparse.ArgumentParser(description="Run O08 hybrid/rerank/final routed gate.")
    parser.add_argument("--cases", default=str(DEFAULT_CASES))
    parser.add_argument("--base-runtime", default=str(DEFAULT_BASE_RUNTIME))
    parser.add_argument("--optimized-router-runtime", default=str(DEFAULT_OPT_ROUTER_RUNTIME))
    parser.add_argument("--output-dir", default=str(DEFAULT_OUTPUT_DIR))
    parser.add_argument("--final-dir", default=str(DEFAULT_FINAL_DIR))
    parser.add_argument("--run-id", default="hybrid_rerank_gate_v1")
    parser.add_argument("--variants", nargs="+", default=list(FINAL_VARIANTS), choices=list(FINAL_VARIANTS))
    parser.add_argument("--limit", type=int, default=0)
    args = parser.parse_args()
    report = run_hybrid_rerank_final_gate(
        cases_path=repo_path(args.cases),
        base_runtime_path=repo_path(args.base_runtime),
        opt_router_runtime_path=repo_path(args.optimized_router_runtime),
        output_dir=repo_path(args.output_dir),
        final_dir=repo_path(args.final_dir),
        run_id=args.run_id,
        variants=list(args.variants),
        limit=args.limit or None,
    )
    selected = report["selected_final_profile"]
    print(json.dumps({"report": report["report_source_path"], **selected}, ensure_ascii=False, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
