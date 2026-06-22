from __future__ import annotations

import argparse
import csv
import json
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from src.eval.aligned_oracle_generation_runner import (
    CORPUS_SNAPSHOT_ID,
    DEFAULT_CASES,
    DOMAIN_SET_ID,
    GENERATION_METRICS,
    TRACK,
    _git_sha,
    _relative,
    load_jsonl,
    normalize_generation_case,
    repo_path,
    run_aligned_oracle_generation_eval,
    write_json,
)
from src.runtime.config_loader import REPO_ROOT


DEFAULT_OUTPUT_DIR = REPO_ROOT / "reports" / "experiments" / "aligned_generation_model_compare_v1"


def _utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def _write_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if not rows:
        path.write_text("", encoding="utf-8")
        return
    keys = sorted({key for row in rows for key in row})
    preferred = ["model_id", "run_id", *sorted(GENERATION_METRICS)]
    fieldnames = [key for key in preferred if key in keys]
    fieldnames.extend(key for key in keys if key not in set(fieldnames))
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def _metric_index(report: dict[str, Any]) -> dict[str, float]:
    return {str(row["metric_name"]): float(row["value"]) for row in report.get("metrics", [])}


def _dataset_composition(cases_path: Path) -> dict[str, Any]:
    cases = [normalize_generation_case(row) for row in load_jsonl(cases_path)]
    return {
        "case_count": len(cases),
        "domains": dict(sorted(Counter(case.domain for case in cases).items())),
        "splits": dict(sorted(Counter(case.split for case in cases).items())),
        "construction_methods": dict(sorted(Counter(case.construction_method for case in cases).items())),
        "label_strengths": dict(sorted(Counter(case.label_strength for case in cases).items())),
        "class_distribution": dict(sorted(Counter(case.category for case in cases).items())),
        "heldout_or_hidden_involved": False,
    }


def _aggregate_metric_rows(
    *,
    reports: dict[str, dict[str, Any]],
    comparison_path: Path,
) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for model_id, report in reports.items():
        for metric in report.get("metrics", []) or []:
            metric_name = str(metric.get("metric_name", ""))
            if metric_name not in GENERATION_METRICS:
                continue
            rows.append(
                {
                    "layer": "E4 Generation",
                    "metric_name": f"{model_id}.{metric_name}",
                    "value": float(metric.get("value", 0.0)),
                    "metric_type": metric.get("metric_type", "gate"),
                    "gate_status": metric.get("gate_status", "not_configured"),
                    "threshold": metric.get("threshold"),
                    "blocking_level": metric.get("blocking_level", "warning"),
                    "owner_layer": "generation",
                    "source_path": _relative(comparison_path),
                    "notes": f"Model={model_id}; same oracle evidence and scorer.",
                }
            )
    return rows


def _aggregate_failure_slices(reports: dict[str, dict[str, Any]], output_dir: Path) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for model_id, report in reports.items():
        for item in report.get("failure_slices", []) or []:
            rows.append(
                {
                    "failure_tag": f"{model_id}.{item.get('failure_tag', '')}",
                    "count": item.get("count", 0),
                    "primary_failure_layer": item.get("primary_failure_layer", "generation"),
                    "contributing_layers": item.get("contributing_layers", ["generation"]),
                    "owner_layer": "generation",
                    "fix_route": item.get("fix_route", "generation_prompt_or_model_update"),
                    "source_path": _relative(output_dir / model_id / "details.jsonl"),
                }
            )
    return rows


def _write_aggregate_report(
    *,
    output_dir: Path,
    run_id: str,
    cases_path: Path,
    prediction_map: dict[str, Path],
    reports: dict[str, dict[str, Any]],
    comparison_rows: list[dict[str, Any]],
) -> dict[str, Any]:
    output_dir.mkdir(parents=True, exist_ok=True)
    comparison_path = output_dir / "comparison.csv"
    report_path = output_dir / "report.json"
    manifest_path = output_dir / "manifest.json"
    _write_csv(comparison_path, comparison_rows)

    model_ids = list(prediction_map)
    dataset_composition = _dataset_composition(cases_path)
    split_counts = dataset_composition.get("splits", {})
    split = next(iter(split_counts)) if len(split_counts) == 1 else "mixed"
    manifest = {
        "schema_version": "eval_run_manifest_v1",
        "run_id": run_id,
        "created_at": _utc_now(),
        "result_type": "formal",
        "git_sha": _git_sha(),
        "track": TRACK,
        "domain_set_id": DOMAIN_SET_ID,
        "runtime_profile": "oracle_evidence_generation_model_compare_v1",
        "domain_config_dir": "not_applicable",
        "runtime_backend": "oracle_evidence_runner",
        "agent_backend": "not_applicable",
        "response_mode": "external_jsonl",
        "model_ids": model_ids,
        "prompt_version": "oracle_evidence_generation_prompt_v1",
        "embedding_backend": "not_applicable",
        "reranker_backend": "not_applicable",
        "corpus_snapshot_id": CORPUS_SNAPSHOT_ID,
        "case_set_id": cases_path.stem,
        "case_source_path": _relative(cases_path),
        "split": split,
        "case_count": dataset_composition["case_count"],
        "output_paths": {
            "comparison": _relative(comparison_path),
            "report": _relative(report_path),
            "model_reports": {model_id: _relative(output_dir / model_id / "report.json") for model_id in model_ids},
            "model_predictions": {model_id: _relative(path) for model_id, path in prediction_map.items()},
        },
        "notes": {
            "retrieval_used": False,
            "rerank_used": False,
            "individual_model_reports_are_diagnostic": True,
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
        "runtime_profile": "oracle_evidence_generation_model_compare_v1",
        "domain_config_dir": "not_applicable",
        "case_set_id": cases_path.stem,
        "case_source_path": _relative(cases_path),
        "prediction_path": "model_specific",
        "trace_path": "model_specific",
        "score_path": "model_specific",
        "details_path": "model_specific",
        "report_source_path": _relative(report_path),
        "dataset_composition": dataset_composition,
        "metrics": _aggregate_metric_rows(reports=reports, comparison_path=comparison_path),
        "failure_slices": _aggregate_failure_slices(reports, output_dir),
        "claim_boundary": {
            "allowed_claims": [
                "Generators were compared on the same oracle-evidence generation cases.",
                "The comparison uses the same D03 scorer and fixed evidence for every model.",
                "Metrics describe answer-level generation behavior, not retrieval quality.",
            ],
            "disallowed_claims": [
                "Retrieval or routing quality was measured in D03.",
                "The studentaid SFT/DPO adapters were trained for all four Doc2Dial domains.",
                "The heuristic scorer replaces human evaluation for final safety claims.",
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


def run_generation_model_compare(
    *,
    cases_path: Path,
    output_dir: Path,
    run_id: str,
    prediction_map: dict[str, Path],
) -> dict[str, Any]:
    reports: dict[str, dict[str, Any]] = {}
    comparison_rows: list[dict[str, Any]] = []
    for model_id, prediction_path in prediction_map.items():
        if not prediction_path.exists():
            raise FileNotFoundError(f"Missing predictions for {model_id}: {prediction_path}")
        model_run_id = f"{run_id}_{model_id}"
        report = run_aligned_oracle_generation_eval(
            cases_path=cases_path,
            output_dir=output_dir / model_id,
            run_id=model_run_id,
            result_type="diagnostic",
            response_mode="external_jsonl",
            model_id=model_id,
            predictions_in=prediction_path,
        )
        reports[model_id] = report
        values = _metric_index(report)
        comparison_rows.append(
            {
                "model_id": model_id,
                "run_id": model_run_id,
                **{metric: round(values.get(metric, 0.0), 6) for metric in sorted(GENERATION_METRICS)},
            }
        )

    return _write_aggregate_report(
        output_dir=output_dir,
        run_id=run_id,
        cases_path=cases_path,
        prediction_map=prediction_map,
        reports=reports,
        comparison_rows=comparison_rows,
    )


def _prediction_map_from_args(args: argparse.Namespace) -> dict[str, Path]:
    if args.predictions:
        if len(args.predictions) % 2 != 0:
            raise ValueError("--predictions must be pairs: MODEL_ID PATH")
        items = iter(args.predictions)
        return {str(model_id): repo_path(path) for model_id, path in zip(items, items, strict=True)}
    prediction_dir = repo_path(args.prediction_dir)
    return {
        "base": prediction_dir / "base_predictions.jsonl",
        "sft": prediction_dir / "sft_predictions.jsonl",
        "dpo": prediction_dir / "dpo_predictions.jsonl",
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Score and compare D03 real-model oracle-evidence predictions.")
    parser.add_argument("--cases", default=str(DEFAULT_CASES))
    parser.add_argument("--output-dir", default=str(DEFAULT_OUTPUT_DIR))
    parser.add_argument("--run-id", default="aligned_generation_model_compare_v1")
    parser.add_argument("--prediction-dir", default=str(DEFAULT_OUTPUT_DIR / "predictions"))
    parser.add_argument(
        "--predictions",
        nargs="*",
        default=[],
        help="Optional pairs: MODEL_ID PREDICTIONS_JSONL. Overrides --prediction-dir.",
    )
    args = parser.parse_args()

    report = run_generation_model_compare(
        cases_path=repo_path(args.cases),
        output_dir=repo_path(args.output_dir),
        run_id=args.run_id,
        prediction_map=_prediction_map_from_args(args),
    )
    preview = {
        row["metric_name"]: row["value"]
        for row in report["metrics"]
        if row["metric_name"].endswith(".aligned_grounded_correct_rate")
        or row["metric_name"].endswith(".unsupported_claim_rate")
    }
    print(json.dumps({"report": report["report_source_path"], "metrics": preview}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
