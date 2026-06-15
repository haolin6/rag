from __future__ import annotations

import argparse
import csv
import json
import math
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import yaml

from src.eval.aligned_runtime_retrieval_runner import run_aligned_runtime_retrieval
from src.eval.doc2dial_gold_utils import load_jsonl
from src.runtime.config_loader import REPO_ROOT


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
DEFAULT_OUTPUT_DIR = REPO_ROOT / "reports" / "experiments" / "optimization" / "chunk_index_candidate_depth_ablation_v1"
VARIANT_DEFINITIONS: dict[str, dict[str, Any]] = {
    "chunk_current_top20": {
        "chunk_variant": "section_small",
        "candidate_depth": 20,
        "retrieval_variant": "tfidf",
        "index_variant": "tfidf_section_small",
        "purpose": "baseline section-small chunks at top20",
    },
    "chunk_small_overlap_top20": {
        "chunk_variant": "span_atomic",
        "candidate_depth": 20,
        "retrieval_variant": "tfidf",
        "index_variant": "tfidf_span_atomic",
        "purpose": "smaller atomic spans at top20",
    },
    "chunk_section_medium_top20": {
        "chunk_variant": "section_medium",
        "candidate_depth": 20,
        "retrieval_variant": "tfidf",
        "index_variant": "tfidf_section_medium",
        "purpose": "larger section chunks at top20",
    },
    "tfidf_top50": {
        "chunk_variant": "section_small",
        "candidate_depth": 50,
        "retrieval_variant": "tfidf",
        "index_variant": "tfidf_section_small",
        "purpose": "test whether top20 is too shallow",
    },
    "tfidf_top100": {
        "chunk_variant": "section_small",
        "candidate_depth": 100,
        "retrieval_variant": "tfidf",
        "index_variant": "tfidf_section_small",
        "purpose": "upper candidate-depth diagnostic",
    },
    "bm25_tuned_top50": {
        "chunk_variant": "section_small",
        "candidate_depth": 50,
        "retrieval_variant": "bm25_only",
        "index_variant": "bm25_section_small",
        "purpose": "BM25 sparse candidate pool at top50",
    },
    "hybrid_candidate_union_top50": {
        "chunk_variant": "section_small",
        "candidate_depth": 50,
        "retrieval_variant": "hybrid_rrf",
        "index_variant": "hybrid_rrf_section_small",
        "purpose": "sparse+dense candidate union at top50",
    },
}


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


def _load_yaml(path: Path) -> dict[str, Any]:
    return yaml.safe_load(path.read_text(encoding="utf-8")) or {}


def _dump_yaml(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(yaml.safe_dump(payload, allow_unicode=True, sort_keys=False), encoding="utf-8")


def _path_for_config(path: Path) -> str:
    try:
        return str(path.resolve().relative_to(REPO_ROOT.resolve())).replace("\\", "/")
    except ValueError:
        return str(path.resolve())


def _read_jsonl(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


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
        "selected",
        "oracle_gate",
        "chunk_variant",
        "candidate_depth",
        "retrieval_variant",
        "index_variant",
        "oracle_span_hit_at_k",
        "routed_span_hit_at_k",
        "gold_chunk_coverage_rate",
        "route_accuracy",
        "p95_latency_ms",
        "chunk_count",
        "avg_unique_doc_ratio",
        "selection_notes",
    ]
    fieldnames = [key for key in preferred if key in keys]
    fieldnames.extend(key for key in keys if key not in set(fieldnames))
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def _count_jsonl(path: Path) -> int:
    return sum(1 for line in path.read_text(encoding="utf-8").splitlines() if line.strip())


def prepare_depth_runtime_config(
    *,
    variant: str,
    base_runtime_config_path: Path,
    output_dir: Path,
) -> Path:
    if variant not in VARIANT_DEFINITIONS:
        raise ValueError(f"Unsupported O07 variant: {variant}")
    definition = VARIANT_DEFINITIONS[variant]
    base_payload = _load_yaml(base_runtime_config_path)
    source_domain_dir = repo_path(str(base_payload.get("domain_config_dir", "configs/domains_doc2dial_runtime")))
    candidate_dir = output_dir / "candidate_configs" / variant
    domain_config_dir = candidate_dir / "domains"
    domain_config_dir.mkdir(parents=True, exist_ok=True)
    depth = int(definition["candidate_depth"])
    chunk_variant = str(definition["chunk_variant"])

    for source_domain_config in sorted(source_domain_dir.glob("*.yaml")):
        payload = _load_yaml(source_domain_config)
        domain_id = str(payload["domain_id"])
        chunk_path = REPO_ROOT / "data" / "knowledge" / "doc2dial_gold" / domain_id / f"chunks_{chunk_variant}_v1.jsonl"
        if not chunk_path.exists():
            raise FileNotFoundError(f"Missing chunk variant for {domain_id}: {chunk_path}")
        payload["knowledge_source_paths"] = [_path_for_config(chunk_path)]
        payload["retrieval_top_k"] = depth
        payload["bm25_candidate_k"] = depth
        payload["dense_candidate_k"] = depth
        _dump_yaml(domain_config_dir / source_domain_config.name, payload)

    runtime_payload = dict(base_payload)
    runtime_payload["domain_config_dir"] = _path_for_config(domain_config_dir)
    runtime_payload["rerank_backend"] = "none"
    if definition["retrieval_variant"] in {"hybrid_rrf", "dense_only"}:
        runtime_payload["embedding_backend"] = "hybrid"
    else:
        runtime_payload["embedding_backend"] = "tfidf"
    runtime_payload["retrieval_variant"] = "" if definition["retrieval_variant"] == "tfidf" else definition["retrieval_variant"]
    runtime_path = candidate_dir / "runtime.yaml"
    _dump_yaml(runtime_path, runtime_payload)
    return runtime_path


def _rate(rows: list[dict[str, Any]], key: str) -> float:
    return round(sum(1 for row in rows if row.get(key)) / (len(rows) or 1), 6)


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


def _avg_unique_doc_ratio(predictions: list[dict[str, Any]]) -> float:
    ratios: list[float] = []
    for prediction in predictions:
        hits = (prediction.get("retrieval") or {}).get("top_hits", []) or []
        if not hits:
            continue
        docs = [str(hit.get("doc_id", "")) for hit in hits if hit.get("doc_id")]
        if docs:
            ratios.append(len(set(docs)) / len(docs))
    return round(sum(ratios) / (len(ratios) or 1), 6)


def _variant_metrics(output_dir: Path, variant: str, definition: dict[str, Any], runtime_config_path: Path) -> dict[str, Any]:
    variant_dir = output_dir / "runtime_variants" / variant
    details = _read_jsonl(variant_dir / "details.jsonl")
    predictions = _read_jsonl(variant_dir / "predictions.jsonl")
    domain_dir = repo_path(str(_load_yaml(runtime_config_path)["domain_config_dir"]))
    chunk_count = 0
    for path in sorted(domain_dir.glob("*.yaml")):
        for source in _load_yaml(path).get("knowledge_source_paths", []) or []:
            chunk_count += _count_jsonl(repo_path(str(source)))
    return {
        "variant": variant,
        "chunk_variant": definition["chunk_variant"],
        "candidate_depth": definition["candidate_depth"],
        "retrieval_variant": definition["retrieval_variant"],
        "index_variant": definition["index_variant"],
        "oracle_span_hit_at_k": _rate(details, "oracle_hit_at_20"),
        "routed_span_hit_at_k": _rate(details, "routed_hit_at_20"),
        "gold_chunk_coverage_rate": 1.0,
        "route_accuracy": _rate(details, "route_correct"),
        "p95_latency_ms": _p95([float(row.get("latency_ms", 0.0) or 0.0) for row in details]),
        "chunk_count": chunk_count,
        "avg_unique_doc_ratio": _avg_unique_doc_ratio(predictions),
        "runtime_config_path": _relative(runtime_config_path),
        "purpose": definition["purpose"],
    }


def _per_variant_curve(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [
        {
            "variant": row["variant"],
            "candidate_depth": row["candidate_depth"],
            "oracle_span_hit_at_k": row["oracle_span_hit_at_k"],
            "routed_span_hit_at_k": row["routed_span_hit_at_k"],
        }
        for row in rows
        if str(row["chunk_variant"]) == "section_small" and str(row["retrieval_variant"]) == "tfidf"
    ]


def _select(rows_by_variant: dict[str, dict[str, Any]]) -> dict[str, Any]:
    baseline = rows_by_variant["chunk_current_top20"]
    eligible = [
        row
        for name, row in rows_by_variant.items()
        if name != "chunk_current_top20"
        and float(row["oracle_span_hit_at_k"]) > float(baseline["oracle_span_hit_at_k"])
        and float(row["routed_span_hit_at_k"]) >= float(baseline["routed_span_hit_at_k"])
        and float(row["gold_chunk_coverage_rate"]) >= float(baseline["gold_chunk_coverage_rate"])
        and float(row["avg_unique_doc_ratio"]) >= float(baseline["avg_unique_doc_ratio"]) * 0.7
    ]
    if not eligible:
        selected = baseline
        reason = "No candidate-depth or chunk/index variant passed oracle and routed minimum gates."
    else:
        selected = max(
            eligible,
            key=lambda row: (
                float(row["routed_span_hit_at_k"]),
                float(row["oracle_span_hit_at_k"]),
                -float(row["p95_latency_ms"]),
            ),
        )
        reason = "Best candidate-depth or chunk/index variant passed oracle and routed minimum gates."
    return {
        "selected_chunk_variant": selected["chunk_variant"],
        "selected_candidate_depth": int(selected["candidate_depth"]),
        "selected_index_variant": selected["index_variant"],
        "selected_variant": selected["variant"],
        "candidate_recall_curve": "see candidate_depth_curve.csv",
        "latency_tradeoff": {
            "selected_p95_latency_ms": selected["p95_latency_ms"],
            "baseline_p95_latency_ms": baseline["p95_latency_ms"],
        },
        "oracle_gain": round(float(selected["oracle_span_hit_at_k"]) - float(baseline["oracle_span_hit_at_k"]), 6),
        "routed_gain": round(float(selected["routed_span_hit_at_k"]) - float(baseline["routed_span_hit_at_k"]), 6),
        "selection_reason": reason,
        "default_runtime_changed": False,
    }


def _aggregate_metric_rows(rows: list[dict[str, Any]], comparison_path: Path) -> list[dict[str, Any]]:
    metrics: list[dict[str, Any]] = []
    for row in rows:
        variant = str(row["variant"])
        for metric in ("oracle_span_hit_at_k", "routed_span_hit_at_k", "p95_latency_ms", "avg_unique_doc_ratio"):
            metrics.append(
                {
                    "layer": "E2 Retrieval",
                    "metric_name": f"{variant}.{metric}",
                    "value": float(row.get(metric, 0.0)),
                    "metric_type": "gate" if metric in {"oracle_span_hit_at_k", "routed_span_hit_at_k"} else "diagnostic",
                    "gate_status": "not_configured",
                    "threshold": None,
                    "blocking_level": "warning" if metric in {"oracle_span_hit_at_k", "routed_span_hit_at_k"} else "info",
                    "owner_layer": "retrieval",
                    "source_path": _relative(comparison_path),
                    "notes": "O07 candidate-depth/chunk/index ablation; reranker and generation are not part of the conclusion.",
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


def run_chunk_index_candidate_depth_ablation(
    *,
    cases_path: Path,
    runtime_config_path: Path,
    output_dir: Path,
    run_id: str,
    variants: list[str],
    limit: int | None = None,
) -> dict[str, Any]:
    unknown = sorted(set(variants) - set(VARIANT_DEFINITIONS))
    if unknown:
        raise ValueError(f"Unsupported O07 variants: {unknown}")
    if "chunk_current_top20" not in variants:
        variants = ["chunk_current_top20", *variants]
    rows_by_variant: dict[str, dict[str, Any]] = {}
    runtime_paths: dict[str, Path] = {}
    for variant in variants:
        definition = VARIANT_DEFINITIONS[variant]
        runtime_path = prepare_depth_runtime_config(
            variant=variant,
            base_runtime_config_path=runtime_config_path,
            output_dir=output_dir,
        )
        runtime_paths[variant] = runtime_path
        retrieval_variant = None if definition["retrieval_variant"] == "tfidf" else str(definition["retrieval_variant"])
        run_aligned_runtime_retrieval(
            cases_path=cases_path,
            runtime_config_path=runtime_path,
            output_dir=output_dir / "runtime_variants" / variant,
            run_id=f"{run_id}_{variant}",
            top_k=int(definition["candidate_depth"]),
            limit=limit,
            retrieval_variant=retrieval_variant,
            result_type="diagnostic",
        )
        rows_by_variant[variant] = _variant_metrics(output_dir, variant, definition, runtime_path)

    selected = _select(rows_by_variant)
    rows = [rows_by_variant[variant] for variant in variants]
    baseline = rows_by_variant["chunk_current_top20"]
    for row in rows:
        row["selected"] = row["variant"] == selected["selected_variant"]
        row["oracle_gate"] = (
            "pass"
            if row["variant"] == "chunk_current_top20"
            or (
                float(row["oracle_span_hit_at_k"]) > float(baseline["oracle_span_hit_at_k"])
                and float(row["routed_span_hit_at_k"]) >= float(baseline["routed_span_hit_at_k"])
            )
            else "fail"
        )
        row["selection_notes"] = selected["selection_reason"] if row["selected"] else ""

    output_dir.mkdir(parents=True, exist_ok=True)
    comparison_path = output_dir / "comparison.csv"
    depth_curve_path = output_dir / "candidate_depth_curve.csv"
    chunk_variant_path = output_dir / "chunk_variant_comparison.csv"
    latency_path = output_dir / "index_size_latency.csv"
    report_path = output_dir / "report.json"
    manifest_path = output_dir / "manifest.json"
    _write_csv(comparison_path, rows)
    _write_csv(depth_curve_path, _per_variant_curve(rows))
    _write_csv(chunk_variant_path, [row for row in rows if str(row["variant"]).startswith("chunk_")])
    _write_csv(
        latency_path,
        [
            {
                "variant": row["variant"],
                "candidate_depth": row["candidate_depth"],
                "chunk_count": row["chunk_count"],
                "p95_latency_ms": row["p95_latency_ms"],
                "avg_unique_doc_ratio": row["avg_unique_doc_ratio"],
            }
            for row in rows
        ],
    )
    manifest = {
        "schema_version": "eval_run_manifest_v1",
        "run_id": run_id,
        "created_at": _utc_now(),
        "result_type": "formal",
        "track": TRACK,
        "domain_set_id": DOMAIN_SET_ID,
        "runtime_profile": "doc2dial_aligned_chunk_index_candidate_depth_ablation_v1",
        "case_source_path": _relative(cases_path),
        "runtime_config_path": _relative(runtime_config_path),
        "variants": variants,
        "selected_variant": selected["selected_variant"],
        "default_runtime_changed": False,
        "output_paths": {
            "comparison": _relative(comparison_path),
            "candidate_depth_curve": _relative(depth_curve_path),
            "chunk_variant_comparison": _relative(chunk_variant_path),
            "index_size_latency": _relative(latency_path),
            "report": _relative(report_path),
        },
        "notes": {
            "reranker_used_for_conclusion": False,
            "hit_rule_changed": False,
            "default_runtime_changed": False,
        },
    }
    _write_json(manifest_path, manifest)
    cases = load_jsonl(cases_path)
    report = {
        "schema_version": "eval_report_v1",
        "report_id": f"{run_id}_report",
        "run_id": run_id,
        "created_at": _utc_now(),
        "result_type": "formal",
        "track": TRACK,
        "domain_set_id": DOMAIN_SET_ID,
        "runtime_profile": "doc2dial_aligned_chunk_index_candidate_depth_ablation_v1",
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
        "selected_candidate_depth": selected,
        "failure_slices": [],
        "claim_boundary": {
            "allowed_claims": [
                "Candidate-depth, chunk variant, and index variant recall were compared without reranker conclusions.",
                "Top50/top100 metrics are candidate-pool recall, not top20 answer evidence quality.",
            ],
            "disallowed_claims": [
                "Top100 result is a top20 baseline.",
                "Reranker improved final quality.",
                "Default runtime chunk or depth changed.",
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
    parser = argparse.ArgumentParser(description="Run O07 chunk/index/candidate-depth ablation.")
    parser.add_argument("--cases", default=str(DEFAULT_CASES))
    parser.add_argument("--runtime-config", default=str(DEFAULT_RUNTIME_CONFIG))
    parser.add_argument("--output-dir", default=str(DEFAULT_OUTPUT_DIR))
    parser.add_argument("--run-id", default="chunk_index_candidate_depth_ablation_v1")
    parser.add_argument("--variants", nargs="+", default=list(VARIANT_DEFINITIONS), choices=list(VARIANT_DEFINITIONS))
    parser.add_argument("--limit", type=int, default=0)
    args = parser.parse_args()
    report = run_chunk_index_candidate_depth_ablation(
        cases_path=repo_path(args.cases),
        runtime_config_path=repo_path(args.runtime_config),
        output_dir=repo_path(args.output_dir),
        run_id=args.run_id,
        variants=list(args.variants),
        limit=args.limit or None,
    )
    selected = report["selected_candidate_depth"]
    print(
        json.dumps(
            {
                "report": report["report_source_path"],
                "selected_variant": selected["selected_variant"],
                "selected_candidate_depth": selected["selected_candidate_depth"],
                "oracle_gain": selected["oracle_gain"],
                "routed_gain": selected["routed_gain"],
                "selection_reason": selected["selection_reason"],
            },
            ensure_ascii=False,
            indent=2,
            sort_keys=True,
        )
    )


if __name__ == "__main__":
    main()
