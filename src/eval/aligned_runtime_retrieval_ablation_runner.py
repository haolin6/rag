from __future__ import annotations

import argparse
import csv
import json
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from src.eval.aligned_runtime_retrieval_runner import (
    CORPUS_SNAPSHOT_ID,
    DOMAIN_SET_ID,
    TRACK,
    VARIANT_CONFIGS,
    _git_sha,
    _relative,
    repo_path,
    run_aligned_runtime_retrieval,
    write_json,
)
from src.eval.doc2dial_gold_utils import load_jsonl
from src.runtime.config_loader import REPO_ROOT


DEFAULT_OUTPUT_DIR = REPO_ROOT / "reports" / "experiments" / "aligned_runtime_retrieval_ablation_v1"
SUMMARY_METRICS = {
    "oracle_span_hit_at_20",
    "aligned_runtime_span_hit_at_20",
    "route_accuracy",
    "span_hit_at_20_given_route_correct",
    "routed_minus_oracle_gap",
    "rewrite_harm_rate",
    "gold_chunk_coverage_rate",
}


def _utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def _write_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if not rows:
        path.write_text("", encoding="utf-8")
        return
    keys = sorted({key for row in rows for key in row})
    preferred = ["variant", "run_id", *sorted(SUMMARY_METRICS)]
    fieldnames = [key for key in preferred if key in keys]
    fieldnames.extend(key for key in keys if key not in set(fieldnames))
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def _metric_index(report: dict[str, Any]) -> dict[str, float]:
    return {str(row["metric_name"]): float(row["value"]) for row in report.get("metrics", [])}


def _case_composition(cases: list[dict[str, Any]]) -> dict[str, Any]:
    return {
        "case_count": len(cases),
        "domains": dict(sorted(Counter(str(row["domain"]) for row in cases).items())),
        "splits": dict(sorted(Counter(str(row.get("split", "validation")) for row in cases).items())),
        "construction_methods": {"dataset_native": len(cases)},
        "label_strengths": {"gold_span": len(cases)},
        "class_distribution": dict(sorted(Counter(str(row.get("case_category", "")) for row in cases).items())),
        "heldout_or_hidden_involved": False,
    }


def _aggregate_metric_rows(
    *,
    reports: dict[str, dict[str, Any]],
    comparison_path: Path,
) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for variant, report in reports.items():
        for metric in report.get("metrics", []) or []:
            metric_name = str(metric.get("metric_name", ""))
            if metric_name not in SUMMARY_METRICS and not metric_name.startswith("primary_failure_layer."):
                continue
            rows.append(
                {
                    "layer": "E2 Retrieval",
                    "metric_name": f"{variant}.{metric_name}",
                    "value": float(metric.get("value", 0.0)),
                    "metric_type": metric.get("metric_type", "diagnostic"),
                    "gate_status": metric.get("gate_status", "not_configured"),
                    "threshold": metric.get("threshold"),
                    "blocking_level": metric.get("blocking_level", "info"),
                    "owner_layer": metric.get("owner_layer", "retrieval"),
                    "source_path": _relative(comparison_path),
                    "notes": f"Variant={variant}; {metric.get('notes', '')}".strip(),
                }
            )
    return rows


def _aggregate_failure_slices(reports: dict[str, dict[str, Any]], output_dir: Path) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for variant, report in reports.items():
        for item in report.get("failure_slices", []) or []:
            rows.append(
                {
                    "failure_tag": f"{variant}.{item.get('failure_tag', '')}",
                    "count": item.get("count", 0),
                    "primary_failure_layer": item.get("primary_failure_layer", ""),
                    "contributing_layers": item.get("contributing_layers", []),
                    "owner_layer": item.get("owner_layer", ""),
                    "fix_route": item.get("fix_route", "see_variant_failure_attribution"),
                    "source_path": _relative(output_dir / variant / "failure_attribution.jsonl"),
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
) -> dict[str, Any]:
    output_dir.mkdir(parents=True, exist_ok=True)
    comparison_path = output_dir / "comparison.csv"
    report_path = output_dir / "report.json"
    manifest_path = output_dir / "manifest.json"
    _write_csv(comparison_path, comparison_rows)

    manifest = {
        "schema_version": "eval_run_manifest_v1",
        "run_id": run_id,
        "created_at": _utc_now(),
        "result_type": "formal",
        "git_sha": _git_sha(),
        "track": TRACK,
        "domain_set_id": DOMAIN_SET_ID,
        "runtime_profile": "doc2dial_aligned_runtime_retrieval_ablation_v1",
        "domain_config_dir": reports[variants[0]].get("domain_config_dir", ""),
        "runtime_backend": "native",
        "agent_backend": "native",
        "response_mode": "template",
        "embedding_backend": "variant_specific",
        "router_backend": reports[variants[0]].get("router_backend", "keyword_tfidf"),
        "router_embedding_backend": reports[variants[0]].get("router_embedding_backend", "tfidf"),
        "router_sentence_transformer_model": reports[variants[0]].get("router_sentence_transformer_model", ""),
        "reranker_backend": "none",
        "corpus_snapshot_id": CORPUS_SNAPSHOT_ID,
        "case_set_id": cases_path.stem,
        "case_source_path": _relative(cases_path),
        "split": "validation",
        "case_count": len(cases),
        "variants": variants,
        "output_paths": {
            "comparison": _relative(comparison_path),
            "report": _relative(report_path),
            "variant_reports": {
                variant: _relative(output_dir / variant / "report.json") for variant in variants
            },
        },
        "notes": {
            "runtime_config_path": _relative(runtime_config_path),
            "hit_rule": "doc_id_and_span_ids_overlap",
            "individual_variant_reports_are_diagnostic": True,
            "router_fixed": True,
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
        "runtime_profile": "doc2dial_aligned_runtime_retrieval_ablation_v1",
        "domain_config_dir": manifest["domain_config_dir"],
        "embedding_backend": "variant_specific",
        "router_backend": manifest["router_backend"],
        "router_embedding_backend": manifest["router_embedding_backend"],
        "router_sentence_transformer_model": manifest["router_sentence_transformer_model"],
        "reranker_backend": "none",
        "case_set_id": cases_path.stem,
        "case_source_path": _relative(cases_path),
        "prediction_path": "variant_specific",
        "trace_path": "variant_specific",
        "score_path": "variant_specific",
        "details_path": "variant_specific",
        "report_source_path": _relative(report_path),
        "dataset_composition": _case_composition(cases),
        "metrics": _aggregate_metric_rows(reports=reports, comparison_path=comparison_path),
        "failure_slices": _aggregate_failure_slices(reports, output_dir),
        "claim_boundary": {
            "allowed_claims": [
                "D02 routed runtime retrieval was compared across tfidf, bm25_only, dense_only, and hybrid_rrf variants.",
                "All variants used the same D02 case set, fixed keyword_tfidf router, rewrite logic, doc_id plus span_ids hit rule, and no reranker.",
                "Oracle-domain retrieval upper bound and routed runtime retrieval are reported per variant.",
            ],
            "disallowed_claims": [
                "Generation answer quality was measured.",
                "Reranker quality was measured.",
                "The dense or hybrid variant is production-default unless separately configured.",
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


def run_aligned_runtime_retrieval_ablation(
    *,
    cases_path: Path,
    runtime_config_path: Path,
    output_dir: Path,
    run_id: str,
    variants: list[str],
    top_k: int,
    limit: int | None = None,
) -> dict[str, Any]:
    unknown = sorted(set(variants) - set(VARIANT_CONFIGS))
    if unknown:
        raise ValueError(f"Unsupported variants: {unknown}")

    cases = load_jsonl(cases_path)
    if limit is not None:
        cases = cases[:limit]

    reports: dict[str, dict[str, Any]] = {}
    comparison_rows: list[dict[str, Any]] = []
    for variant in variants:
        variant_run_id = f"{run_id}_{variant}"
        report = run_aligned_runtime_retrieval(
            cases_path=cases_path,
            runtime_config_path=runtime_config_path,
            output_dir=output_dir / variant,
            run_id=variant_run_id,
            top_k=top_k,
            limit=limit,
            retrieval_variant=variant,
            result_type="diagnostic",
        )
        reports[variant] = report
        metric_values = _metric_index(report)
        comparison_rows.append(
            {
                "variant": variant,
                "run_id": variant_run_id,
                **{metric: round(metric_values.get(metric, 0.0), 6) for metric in sorted(SUMMARY_METRICS)},
            }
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
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="Run D02 routed runtime retrieval ablation.")
    parser.add_argument("--cases", default="data/eval/doc2dial_gold_retrieval_validation_v1.jsonl")
    parser.add_argument("--runtime-config", default="configs/runtime/doc2dial_aligned.yaml")
    parser.add_argument("--output-dir", default=str(DEFAULT_OUTPUT_DIR))
    parser.add_argument("--run-id", default="aligned_runtime_retrieval_ablation_v1")
    parser.add_argument("--variants", nargs="+", default=list(VARIANT_CONFIGS), choices=list(VARIANT_CONFIGS))
    parser.add_argument("--top-k", type=int, default=20)
    parser.add_argument("--limit", type=int, default=0)
    args = parser.parse_args()

    report = run_aligned_runtime_retrieval_ablation(
        cases_path=repo_path(args.cases),
        runtime_config_path=repo_path(args.runtime_config),
        output_dir=repo_path(args.output_dir),
        run_id=args.run_id,
        variants=list(args.variants),
        top_k=args.top_k,
        limit=args.limit or None,
    )
    preview = {
        row["metric_name"]: row["value"]
        for row in report["metrics"]
        if row["metric_name"].endswith(".aligned_runtime_span_hit_at_20")
        or row["metric_name"].endswith(".oracle_span_hit_at_20")
    }
    print(json.dumps({"report": report["report_source_path"], "metrics": preview}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
