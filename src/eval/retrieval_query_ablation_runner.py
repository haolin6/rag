from __future__ import annotations

import argparse
import csv
import json
import re
import time
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from src.eval.aligned_runtime_retrieval_runner import _load_engine
from src.eval.doc2dial_gold_utils import (
    compute_gold_metrics,
    first_span_rank,
    hit_payload,
    load_jsonl,
    load_raw_chunks,
    run_gold_retrieval_cases,
)
from src.runtime.config_loader import REPO_ROOT, load_domain_specs, load_runtime_config
from src.runtime.query_expansion import rewrite_query_for_domain
from src.runtime.types import AgentRequest


TRACK = "doc2dial_aligned_runtime"
DOMAIN_SET_ID = "doc2dial_aligned_v1"
DEFAULT_CASES = REPO_ROOT / "data" / "eval" / "doc2dial_gold_retrieval_validation_v1.jsonl"
DEFAULT_RUNTIME_CONFIG = (
    REPO_ROOT
    / "reports"
    / "experiments"
    / "optimization"
    / "router_tuning_v1"
    / "candidate_configs"
    / "alias_expansion"
    / "runtime.yaml"
)
DEFAULT_O04_EXAMPLES = (
    REPO_ROOT
    / "reports"
    / "experiments"
    / "optimization"
    / "retrieval_failure_analysis_v1"
    / "retrieval_failure_examples.jsonl"
)
DEFAULT_OUTPUT_DIR = REPO_ROOT / "reports" / "experiments" / "optimization" / "retrieval_query_ablation_v1"
QUERY_VARIANTS = (
    "current_query_only",
    "runtime_rewritten_query",
    "last_user_plus_query",
    "recent_2_turns_plus_query",
    "rule_resolved_retrieval_query",
)
SUMMARY_METRICS = (
    "oracle_span_hit_at_20",
    "oracle_empty_result_rate",
    "oracle_context_span_hit_at_20",
    "oracle_direct_span_hit_at_20",
    "oracle_history_required_span_hit_at_20",
    "routed_runtime_span_hit_at_20",
    "routed_route_accuracy",
    "routed_span_hit_at_20_given_route_correct",
)


def _utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def repo_path(path: str | Path) -> Path:
    candidate = Path(path)
    return candidate if candidate.is_absolute() else REPO_ROOT / candidate


def _relative(path: Path) -> str:
    try:
        return str(path.resolve().relative_to(REPO_ROOT.resolve())).replace("\\", "/")
    except ValueError:
        return str(path)


def _write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True), encoding="utf-8")


def _write_jsonl(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as handle:
        for row in rows:
            handle.write(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n")


def _write_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if not rows:
        path.write_text("", encoding="utf-8")
        return
    keys = sorted({key for row in rows for key in row})
    preferred = [
        "variant",
        "selected",
        "oracle_gate",
        *SUMMARY_METRICS,
        "history_helpful_count",
        "history_harmful_count",
        "selection_notes",
    ]
    fieldnames = [key for key in preferred if key in keys]
    fieldnames.extend(key for key in keys if key not in set(fieldnames))
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def _strip_role(message: str) -> str:
    cleaned = message.strip()
    if ":" in cleaned:
        return cleaned.split(":", 1)[1].strip()
    if "：" in cleaned:
        return cleaned.split("：", 1)[1].strip()
    return cleaned


def _last_user_messages(dialog_history: list[str], count: int) -> list[str]:
    users = [item for item in dialog_history if item.strip().lower().startswith("user:")]
    return users[-count:]


def _needs_resolution(query: str) -> bool:
    lowered = query.lower()
    tokens = re.findall(r"[A-Za-z0-9]+(?:[-'][A-Za-z0-9]+)?", lowered)
    markers = {"it", "this", "that", "they", "them", "there", "then", "one", "else", "still", "again"}
    return len(tokens) <= 8 or bool(set(tokens) & markers) or "what about" in lowered or "how about" in lowered


def build_retrieval_query(
    case: dict[str, Any],
    variant: str,
    *,
    domain: str,
    query_expansion_mode: str,
    query_rewrite_backend: str,
) -> str:
    if variant not in QUERY_VARIANTS:
        raise ValueError(f"Unsupported retrieval query variant: {variant}")
    query = str(case.get("query", "")).strip()
    dialog_history = [str(item).strip() for item in case.get("dialog_history", []) if str(item).strip()]

    if variant == "current_query_only":
        return query
    if variant == "runtime_rewritten_query":
        return rewrite_query_for_domain(
            query,
            domain,
            tuple(dialog_history),
            rewrite_backend=query_rewrite_backend,
            expansion_mode=query_expansion_mode,
        ).rewritten_query
    if variant == "last_user_plus_query":
        parts = [*(_strip_role(item) for item in _last_user_messages(dialog_history, 1)), query]
        return " ".join(part for part in parts if part)
    if variant == "recent_2_turns_plus_query":
        parts = [*(_strip_role(item) for item in dialog_history[-4:]), query]
        return " ".join(part for part in parts if part)
    if variant == "rule_resolved_retrieval_query":
        if not _needs_resolution(query):
            return query
        history_parts = [_strip_role(item) for item in _last_user_messages(dialog_history, 2)]
        return " ".join(part for part in [*history_parts, query] if part)
    raise ValueError(f"Unsupported retrieval query variant: {variant}")


def _history_required_ids(o04_examples_path: Path) -> set[str]:
    if not o04_examples_path.exists():
        return set()
    output = set()
    for row in load_jsonl(o04_examples_path):
        if "history_required_miss" in set(row.get("failure_buckets", []) or []):
            output.add(str(row["case_id"]))
    return output


def _metric_by_slice(details: list[dict[str, Any]], case_ids: set[str]) -> float:
    selected = [row for row in details if str(row["id"]) in case_ids]
    if not selected:
        return 0.0
    return round(sum(1 for row in selected if row.get("span_hit_at_20")) / len(selected), 6)


def _case_slice_ids(
    cases: list[dict[str, Any]],
    *,
    fallback_context_ids: set[str] | None = None,
) -> tuple[set[str], set[str]]:
    explicit_context = {str(row["id"]) for row in cases if bool(row.get("is_context_dependent", False))}
    context = explicit_context or set(fallback_context_ids or set())
    all_ids = {str(row["id"]) for row in cases}
    context &= all_ids
    direct = all_ids - context
    return direct, context


def _query_cases_for_variant(
    cases: list[dict[str, Any]],
    variant: str,
    *,
    runtime_config_path: Path,
) -> list[dict[str, Any]]:
    config = load_runtime_config(runtime_config_path)
    output: list[dict[str, Any]] = []
    for case in cases:
        domain = str(case["domain"])
        next_case = dict(case)
        next_case["query"] = build_retrieval_query(
            case,
            variant,
            domain=domain,
            query_expansion_mode=config.query_expansion_mode,
            query_rewrite_backend=config.query_rewrite_backend,
        )
        output.append(next_case)
    return output


def _run_oracle_variant(
    *,
    cases: list[dict[str, Any]],
    variant: str,
    runtime_config_path: Path,
    output_dir: Path,
    top_k: int,
) -> dict[str, Any]:
    config = load_runtime_config(runtime_config_path)
    specs = load_domain_specs(config.domain_config_dir, knowledge_variant=config.knowledge_variant)
    query_cases = _query_cases_for_variant(cases, variant, runtime_config_path=runtime_config_path)
    predictions = run_gold_retrieval_cases(
        query_cases,
        specs,
        embedding_backend=config.embedding_backend,
        retrieval_variant=config.retrieval_variant or None,
        rerank_backend=config.rerank_backend,
        sentence_transformer_model=config.sentence_transformer_model,
        dense_index_backend=config.dense_index_backend,
        top_k=top_k,
        cross_encoder_model=str(config.cross_encoder_model),
        cross_encoder_batch_size=config.cross_encoder_batch_size,
        cross_encoder_top_n=config.cross_encoder_top_n,
        cross_encoder_fusion_weight=config.cross_encoder_fusion_weight,
    )
    details, metrics = compute_gold_metrics(cases, predictions, top_k=top_k)
    variant_dir = output_dir / "oracle_variants" / variant
    _write_jsonl(variant_dir / "predictions.jsonl", predictions)
    _write_jsonl(variant_dir / "details.jsonl", details)
    _write_json(variant_dir / "metrics.json", metrics)
    return {"predictions": predictions, "details": details, "metrics": metrics}


def _run_routed_variant(
    *,
    cases: list[dict[str, Any]],
    variant: str,
    runtime_config_path: Path,
    output_dir: Path,
    top_k: int,
) -> dict[str, Any]:
    config = load_runtime_config(runtime_config_path)
    engine = _load_engine(config)
    raw_by_domain = {
        domain: load_raw_chunks(spec.knowledge_source_paths)
        for domain, spec in engine.registry._specs.items()  # noqa: SLF001 - eval runner needs loaded specs.
    }
    predictions: list[dict[str, Any]] = []
    details: list[dict[str, Any]] = []
    for case in cases:
        case_id = str(case["id"])
        request = AgentRequest(
            query=str(case.get("query", "")),
            dialog_history=tuple(str(item) for item in case.get("dialog_history", []) or []),
        )
        route = engine.route(request)
        predicted_domain = route.domain if route.confidence >= engine.router_confidence_threshold else ""
        route_correct = predicted_domain == str(case["domain"])
        top_hits: list[dict[str, Any]] = []
        latency_ms = 0.0
        retrieval_query = ""
        if predicted_domain:
            retrieval_query = build_retrieval_query(
                case,
                variant,
                domain=predicted_domain,
                query_expansion_mode=config.query_expansion_mode,
                query_rewrite_backend=config.query_rewrite_backend,
            )
            started = time.perf_counter()
            hits = engine.registry.get_agent(predicted_domain).retriever.retrieve(retrieval_query, top_k=top_k)
            latency_ms = (time.perf_counter() - started) * 1000.0
            raw_rows = raw_by_domain[predicted_domain]
            top_hits = [hit_payload(hit, raw_rows.get(hit.chunk_id, {})) for hit in hits]
        span_rank = first_span_rank(case, top_hits, top_k=top_k)
        predictions.append(
            {
                "id": case_id,
                "case_id": case_id,
                "gold_domain": case.get("domain", ""),
                "predicted_domain": predicted_domain,
                "route_correct": route_correct,
                "query": retrieval_query,
                "top_hits": top_hits,
                "latency_ms": latency_ms,
            }
        )
        details.append(
            {
                "case_id": case_id,
                "gold_domain": case.get("domain", ""),
                "predicted_domain": predicted_domain,
                "route_correct": route_correct,
                "routed_span_rank": span_rank or "",
                "routed_hit_at_20": span_rank is not None and span_rank <= top_k,
                "retrieval_query": retrieval_query,
            }
        )
    route_correct_rows = [row for row in details if row["route_correct"]]
    hit_rows = [row for row in details if row["routed_hit_at_20"]]
    hit_given_route = [row for row in route_correct_rows if row["routed_hit_at_20"]]
    metrics = {
        "routed_runtime_span_hit_at_20": round(len(hit_rows) / (len(details) or 1), 6),
        "routed_route_accuracy": round(len(route_correct_rows) / (len(details) or 1), 6),
        "routed_span_hit_at_20_given_route_correct": round(len(hit_given_route) / (len(route_correct_rows) or 1), 6),
    }
    variant_dir = output_dir / "routed_variants" / variant
    _write_jsonl(variant_dir / "predictions.jsonl", predictions)
    _write_jsonl(variant_dir / "details.jsonl", details)
    _write_json(variant_dir / "metrics.json", metrics)
    return {"predictions": predictions, "details": details, "metrics": metrics}


def _history_delta_rows(
    *,
    baseline_details: list[dict[str, Any]],
    variant_details: dict[str, list[dict[str, Any]]],
    helpful: bool,
) -> list[dict[str, Any]]:
    baseline = {str(row["id"]): row for row in baseline_details}
    output: list[dict[str, Any]] = []
    for variant, rows in variant_details.items():
        if variant == "current_query_only":
            continue
        for row in rows:
            case_id = str(row["id"])
            baseline_hit = bool(baseline[case_id].get("span_hit_at_20"))
            variant_hit = bool(row.get("span_hit_at_20"))
            if helpful and (baseline_hit or not variant_hit):
                continue
            if not helpful and (not baseline_hit or variant_hit):
                continue
            output.append(
                {
                    "case_id": case_id,
                    "variant": variant,
                    "baseline_span_rank": baseline[case_id].get("span_rank", ""),
                    "variant_span_rank": row.get("span_rank", ""),
                    "bucket": "history_helpful" if helpful else "history_harmful",
                }
            )
    return output


def _bucket_rows(
    *,
    cases: list[dict[str, Any]],
    variant_details: dict[str, list[dict[str, Any]]],
    history_required_ids: set[str],
) -> list[dict[str, Any]]:
    direct_ids, context_ids = _case_slice_ids(cases, fallback_context_ids=history_required_ids)
    buckets = {
        "direct": direct_ids,
        "context_dependent": context_ids,
        "history_required_miss": history_required_ids,
    }
    output: list[dict[str, Any]] = []
    for variant, details in variant_details.items():
        for bucket, case_ids in buckets.items():
            selected = [row for row in details if str(row["id"]) in case_ids]
            if not selected:
                continue
            output.append(
                {
                    "variant": variant,
                    "bucket": bucket,
                    "case_count": len(selected),
                    "span_hit_at_20": round(sum(1 for row in selected if row.get("span_hit_at_20")) / len(selected), 6),
                }
            )
    return output


def _oracle_gate(row: dict[str, Any], baseline: dict[str, Any]) -> bool:
    epsilon = 1e-12
    return (
        float(row["oracle_span_hit_at_20"]) > float(baseline["oracle_span_hit_at_20"]) + epsilon
        and float(row["oracle_context_span_hit_at_20"]) + epsilon >= float(baseline["oracle_context_span_hit_at_20"])
        and float(row["oracle_direct_span_hit_at_20"]) + 0.005 >= float(baseline["oracle_direct_span_hit_at_20"])
        and float(row["oracle_empty_result_rate"]) <= float(baseline["oracle_empty_result_rate"]) + epsilon
    )


def _select_variant(rows: dict[str, dict[str, Any]]) -> dict[str, Any]:
    baseline = rows["current_query_only"]
    eligible = [
        row for name, row in rows.items() if name != "current_query_only" and _oracle_gate(row, baseline)
    ]
    if not eligible:
        selected = baseline
        reason = "No non-baseline query construction variant passed the oracle gate."
    else:
        selected = max(
            eligible,
            key=lambda row: (
                float(row["routed_runtime_span_hit_at_20"]),
                float(row["oracle_span_hit_at_20"]),
                float(row["oracle_history_required_span_hit_at_20"]),
                -float(row["history_harmful_count"]),
            ),
        )
        reason = "Best non-baseline query construction variant passed the oracle gate."
    return {
        "schema_version": "selected_retrieval_query_variant_v1",
        "selected_at": _utc_now(),
        "stage_id": "O05_retrieval_query_construction_ablation",
        "selected_retrieval_query_variant": selected["variant"],
        "default_runtime_changed": False,
        "selection_reason": reason,
        "oracle_impact": {
            key: selected.get(key)
            for key in (
                "oracle_span_hit_at_20",
                "oracle_context_span_hit_at_20",
                "oracle_direct_span_hit_at_20",
                "oracle_history_required_span_hit_at_20",
                "oracle_empty_result_rate",
            )
        },
        "routed_impact": {
            key: selected.get(key)
            for key in (
                "routed_runtime_span_hit_at_20",
                "routed_route_accuracy",
                "routed_span_hit_at_20_given_route_correct",
            )
        },
        "baseline_oracle": {
            key: baseline.get(key)
            for key in (
                "oracle_span_hit_at_20",
                "oracle_context_span_hit_at_20",
                "oracle_direct_span_hit_at_20",
                "oracle_history_required_span_hit_at_20",
                "oracle_empty_result_rate",
            )
        },
        "baseline_routed": {
            key: baseline.get(key)
            for key in (
                "routed_runtime_span_hit_at_20",
                "routed_route_accuracy",
                "routed_span_hit_at_20_given_route_correct",
            )
        },
    }


def _aggregate_metric_rows(rows: list[dict[str, Any]], comparison_path: Path) -> list[dict[str, Any]]:
    metrics: list[dict[str, Any]] = []
    for row in rows:
        variant = str(row["variant"])
        for metric in SUMMARY_METRICS:
            metrics.append(
                {
                    "layer": "E2 Retrieval",
                    "metric_name": f"{variant}.{metric}",
                    "value": float(row.get(metric, 0.0)),
                    "metric_type": "gate" if metric in {"oracle_span_hit_at_20", "routed_runtime_span_hit_at_20"} else "diagnostic",
                    "gate_status": "not_configured",
                    "threshold": None,
                    "blocking_level": "warning"
                    if metric in {"oracle_span_hit_at_20", "routed_runtime_span_hit_at_20"}
                    else "info",
                    "owner_layer": "retrieval",
                    "source_path": _relative(comparison_path),
                    "notes": "O05 retrieval query construction ablation; router, search_text, chunking, and generation unchanged.",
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


def run_retrieval_query_ablation(
    *,
    cases_path: Path,
    runtime_config_path: Path,
    output_dir: Path,
    run_id: str,
    variants: list[str],
    o04_examples_path: Path,
    top_k: int = 20,
    limit: int | None = None,
) -> dict[str, Any]:
    unknown = sorted(set(variants) - set(QUERY_VARIANTS))
    if unknown:
        raise ValueError(f"Unsupported retrieval query variants: {unknown}")
    if "current_query_only" not in variants:
        variants = ["current_query_only", *variants]
    cases = load_jsonl(cases_path)
    if limit is not None:
        cases = cases[:limit]
    history_ids = _history_required_ids(o04_examples_path)
    direct_ids, context_ids = _case_slice_ids(cases, fallback_context_ids=history_ids)

    oracle_runs: dict[str, dict[str, Any]] = {}
    routed_runs: dict[str, dict[str, Any]] = {}
    rows: dict[str, dict[str, Any]] = {}
    for variant in variants:
        oracle = _run_oracle_variant(
            cases=cases,
            variant=variant,
            runtime_config_path=runtime_config_path,
            output_dir=output_dir,
            top_k=top_k,
        )
        routed = _run_routed_variant(
            cases=cases,
            variant=variant,
            runtime_config_path=runtime_config_path,
            output_dir=output_dir,
            top_k=top_k,
        )
        oracle_runs[variant] = oracle
        routed_runs[variant] = routed
        details = oracle["details"]
        metrics = oracle["metrics"]
        rows[variant] = {
            "variant": variant,
            "oracle_span_hit_at_20": round(float(metrics.get("span_hit_at_20", 0.0)), 6),
            "oracle_empty_result_rate": round(float(metrics.get("empty_result_rate", 0.0)), 6),
            "oracle_context_span_hit_at_20": _metric_by_slice(details, context_ids),
            "oracle_direct_span_hit_at_20": _metric_by_slice(details, direct_ids),
            "oracle_history_required_span_hit_at_20": _metric_by_slice(details, history_ids),
            **routed["metrics"],
        }

    helpful_rows = _history_delta_rows(
        baseline_details=oracle_runs["current_query_only"]["details"],
        variant_details={variant: oracle_runs[variant]["details"] for variant in variants},
        helpful=True,
    )
    harmful_rows = _history_delta_rows(
        baseline_details=oracle_runs["current_query_only"]["details"],
        variant_details={variant: oracle_runs[variant]["details"] for variant in variants},
        helpful=False,
    )
    helpful_counts = Counter(str(row["variant"]) for row in helpful_rows)
    harmful_counts = Counter(str(row["variant"]) for row in harmful_rows)
    baseline = rows["current_query_only"]
    for variant, row in rows.items():
        row["history_helpful_count"] = helpful_counts.get(variant, 0)
        row["history_harmful_count"] = harmful_counts.get(variant, 0)
        row["oracle_gate"] = "pass" if variant == "current_query_only" or _oracle_gate(row, baseline) else "fail"

    selected = _select_variant(rows)
    comparison_rows = [rows[variant] for variant in variants]
    for row in comparison_rows:
        row["selected"] = str(row["variant"]) == selected["selected_retrieval_query_variant"]
        row["selection_notes"] = selected["selection_reason"] if row["selected"] else ""

    output_dir.mkdir(parents=True, exist_ok=True)
    comparison_path = output_dir / "comparison.csv"
    bucket_path = output_dir / "bucket_comparison.csv"
    helpful_path = output_dir / "history_helpful_retrieval_cases.jsonl"
    harmful_path = output_dir / "history_harmful_retrieval_cases.jsonl"
    report_path = output_dir / "report.json"
    manifest_path = output_dir / "manifest.json"
    selected_path = output_dir / "selected_retrieval_query_variant.json"
    _write_csv(comparison_path, comparison_rows)
    _write_csv(
        bucket_path,
        _bucket_rows(
            cases=cases,
            variant_details={variant: oracle_runs[variant]["details"] for variant in variants},
            history_required_ids=history_ids,
        ),
    )
    _write_jsonl(helpful_path, helpful_rows)
    _write_jsonl(harmful_path, harmful_rows)
    _write_json(selected_path, selected)

    manifest = {
        "schema_version": "eval_run_manifest_v1",
        "run_id": run_id,
        "created_at": _utc_now(),
        "result_type": "formal",
        "track": TRACK,
        "domain_set_id": DOMAIN_SET_ID,
        "runtime_profile": "doc2dial_aligned_retrieval_query_ablation_v1",
        "case_set_id": cases_path.stem,
        "case_source_path": _relative(cases_path),
        "runtime_config_path": _relative(runtime_config_path),
        "variants": variants,
        "selected_retrieval_query_variant": selected["selected_retrieval_query_variant"],
        "default_runtime_changed": False,
        "output_paths": {
            "comparison": _relative(comparison_path),
            "bucket_comparison": _relative(bucket_path),
            "history_helpful_retrieval_cases": _relative(helpful_path),
            "history_harmful_retrieval_cases": _relative(harmful_path),
            "selected_retrieval_query_variant": _relative(selected_path),
            "report": _relative(report_path),
        },
        "notes": {
            "router_changed": False,
            "search_text_changed": False,
            "chunking_changed": False,
            "generation_used": False,
        },
    }
    _write_json(manifest_path, manifest)

    report = {
        "schema_version": "eval_report_v1",
        "report_id": f"{run_id}_report",
        "run_id": run_id,
        "created_at": _utc_now(),
        "result_type": "formal",
        "track": TRACK,
        "domain_set_id": DOMAIN_SET_ID,
        "runtime_profile": "doc2dial_aligned_retrieval_query_ablation_v1",
        "domain_config_dir": _relative(load_runtime_config(runtime_config_path).domain_config_dir),
        "case_set_id": cases_path.stem,
        "case_source_path": _relative(cases_path),
        "prediction_path": "variant_specific",
        "trace_path": "not_applicable",
        "score_path": "variant_specific",
        "details_path": "variant_specific",
        "report_source_path": _relative(report_path),
        "dataset_composition": _dataset_composition(cases),
        "metrics": _aggregate_metric_rows(comparison_rows, comparison_path),
        "selected_retrieval_query_variant": selected,
        "failure_slices": [],
        "claim_boundary": {
            "allowed_claims": [
                "Retrieval query construction variants were compared on oracle-domain retrieval and routed runtime simulation.",
                "Router candidate, retriever backend, search_text, chunks, reranker, and generation remained unchanged.",
            ],
            "disallowed_claims": [
                "Default runtime query rewriting changed.",
                "Search_text or chunking improved.",
                "Generation quality improved.",
            ],
        },
        "ingestion": {
            "ingestion_status": "ready_for_scorecard_ingestion",
            "scorecard_namespace": "aligned_main",
            "required_fields_present": True,
            "rejection_reasons": [],
        },
    }
    _write_json(report_path, report)
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description="Run O05 retrieval query construction ablation.")
    parser.add_argument("--cases", default=str(DEFAULT_CASES))
    parser.add_argument("--runtime-config", default=str(DEFAULT_RUNTIME_CONFIG))
    parser.add_argument("--output-dir", default=str(DEFAULT_OUTPUT_DIR))
    parser.add_argument("--run-id", default="retrieval_query_ablation_v1")
    parser.add_argument("--variants", nargs="+", default=list(QUERY_VARIANTS), choices=list(QUERY_VARIANTS))
    parser.add_argument("--o04-examples", default=str(DEFAULT_O04_EXAMPLES))
    parser.add_argument("--top-k", type=int, default=20)
    parser.add_argument("--limit", type=int, default=0)
    args = parser.parse_args()

    report = run_retrieval_query_ablation(
        cases_path=repo_path(args.cases),
        runtime_config_path=repo_path(args.runtime_config),
        output_dir=repo_path(args.output_dir),
        run_id=args.run_id,
        variants=list(args.variants),
        o04_examples_path=repo_path(args.o04_examples),
        top_k=args.top_k,
        limit=args.limit or None,
    )
    selected = report["selected_retrieval_query_variant"]
    print(
        json.dumps(
            {
                "report": report["report_source_path"],
                "selected_retrieval_query_variant": selected["selected_retrieval_query_variant"],
                "selection_reason": selected["selection_reason"],
                "oracle_impact": selected["oracle_impact"],
                "routed_impact": selected["routed_impact"],
            },
            ensure_ascii=False,
            indent=2,
            sort_keys=True,
        )
    )


if __name__ == "__main__":
    main()
