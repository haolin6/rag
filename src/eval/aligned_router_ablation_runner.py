from __future__ import annotations

import argparse
import csv
import json
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from src.eval.aligned_router_eval_dataset import DOMAIN_SET_ID, TRACK, load_jsonl, repo_path, write_json
from src.eval.aligned_router_eval_runner import (
    ROUTER_VARIANT_CONFIGS,
    _git_sha,
    _relative,
    run_aligned_router_eval,
)
from src.runtime.config_loader import REPO_ROOT


DEFAULT_OUTPUT_DIR = REPO_ROOT / "reports" / "experiments" / "aligned_router_ablation_v1"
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
    preferred = ["variant", "run_id", *sorted(SUMMARY_METRICS)]
    fieldnames = [key for key in preferred if key in keys]
    fieldnames.extend(key for key in keys if key not in set(fieldnames))
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def _metric_index(report: dict[str, Any]) -> dict[str, float]:
    return {str(row["metric_name"]): float(row["value"]) for row in report.get("metrics", [])}


def _dataset_composition(cases: list[dict[str, Any]]) -> dict[str, Any]:
    return {
        "case_count": len(cases),
        "domains": dict(sorted(Counter(str(row.get("domain", "")) for row in cases).items())),
        "splits": dict(sorted(Counter(str(row.get("split", "")) for row in cases).items())),
        "construction_methods": dict(
            sorted(Counter(str((row.get("construction") or {}).get("construction_method", "")) for row in cases).items())
        ),
        "label_strengths": dict(sorted(Counter(str(row.get("label_strength", "")) for row in cases).items())),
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
                    "notes": f"Router variant={variant}; {metric.get('notes', '')}".strip(),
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
                    "primary_failure_layer": "router",
                    "contributing_layers": ["router"],
                    "owner_layer": "router",
                    "fix_route": item.get("fix_route", "router_profile_or_boundary_rule_update"),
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
        "runtime_profile": "doc2dial_aligned_router_ablation_v1",
        "domain_config_dir": reports[variants[0]].get("domain_config_dir", ""),
        "runtime_backend": "native",
        "agent_backend": "native",
        "response_mode": "template",
        "embedding_backend": "router_variant_specific",
        "reranker_backend": "not_applicable",
        "case_set_id": cases_path.stem,
        "case_source_path": _relative(cases_path),
        "split": "dev",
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
            "individual_variant_reports_are_diagnostic": True,
            "retrieval_used": False,
            "generation_used": False,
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
        "runtime_profile": "doc2dial_aligned_router_ablation_v1",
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
                "Router variants were compared on the same D01 aligned router dev set.",
                "Metrics describe domain/fallback routing only.",
                "No retrieval or generation quality is measured by this router ablation.",
            ],
            "disallowed_claims": [
                "Retrieval quality improved.",
                "Generation quality improved.",
                "A router variant is selected for production without checking failure slices and threshold behavior.",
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


def run_aligned_router_ablation(
    *,
    cases_path: Path,
    runtime_config_path: Path,
    output_dir: Path,
    run_id: str,
    variants: list[str],
    validation_profile: str | None = "formal",
    router_sentence_transformer_model: str | None = None,
) -> dict[str, Any]:
    unknown = sorted(set(variants) - set(ROUTER_VARIANT_CONFIGS))
    if unknown:
        raise ValueError(f"Unsupported router variants: {unknown}")
    cases = load_jsonl(cases_path)

    reports: dict[str, dict[str, Any]] = {}
    comparison_rows: list[dict[str, Any]] = []
    for variant in variants:
        variant_run_id = f"{run_id}_{variant}"
        report = run_aligned_router_eval(
            cases_path=cases_path,
            output_dir=output_dir / variant,
            runtime_config_path=runtime_config_path,
            result_type="diagnostic",
            run_id=variant_run_id,
            validation_profile=validation_profile,
            router_variant=variant,
            router_sentence_transformer_model=router_sentence_transformer_model,
        )
        reports[variant] = report
        values = _metric_index(report)
        comparison_rows.append(
            {
                "variant": variant,
                "run_id": variant_run_id,
                **{metric: round(values.get(metric, 0.0), 6) for metric in sorted(SUMMARY_METRICS)},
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
    parser = argparse.ArgumentParser(description="Run D01 router backend ablation.")
    parser.add_argument("--cases", default="data/eval/aligned_router_eval_dev_v1.jsonl")
    parser.add_argument("--runtime-config", default="configs/runtime/doc2dial_aligned.yaml")
    parser.add_argument("--output-dir", default=str(DEFAULT_OUTPUT_DIR))
    parser.add_argument("--run-id", default="aligned_router_ablation_v1")
    parser.add_argument("--variants", nargs="+", default=list(ROUTER_VARIANT_CONFIGS), choices=list(ROUTER_VARIANT_CONFIGS))
    parser.add_argument("--validation-profile", choices=["smoke", "formal", "none"], default="formal")
    parser.add_argument("--router-sentence-transformer-model", default="")
    args = parser.parse_args()

    validation_profile = None if args.validation_profile == "none" else args.validation_profile
    report = run_aligned_router_ablation(
        cases_path=repo_path(args.cases),
        runtime_config_path=repo_path(args.runtime_config),
        output_dir=repo_path(args.output_dir),
        run_id=args.run_id,
        variants=list(args.variants),
        validation_profile=validation_profile,
        router_sentence_transformer_model=args.router_sentence_transformer_model or None,
    )
    preview = {
        row["metric_name"]: row["value"]
        for row in report["metrics"]
        if row["metric_name"].endswith(".aligned_domain_accuracy")
        or row["metric_name"].endswith(".aligned_boundary_fallback_accuracy")
    }
    print(json.dumps({"report": report["report_source_path"], "metrics": preview}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
