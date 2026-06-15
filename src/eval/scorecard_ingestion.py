from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from src.runtime.config_loader import REPO_ROOT


TRACK = "doc2dial_aligned_runtime"
DOMAIN_SET_ID = "doc2dial_aligned_v1"
REQUIRED_REPORT_FIELDS = {
    "schema_version",
    "run_id",
    "result_type",
    "track",
    "domain_set_id",
    "case_set_id",
    "case_source_path",
    "prediction_path",
    "score_path",
    "metrics",
}
REQUIRED_METRIC_FIELDS = {"metric_name", "metric_type", "gate_status", "owner_layer", "source_path"}


def repo_path(path: str | Path) -> Path:
    candidate = Path(path)
    return candidate if candidate.is_absolute() else REPO_ROOT / candidate


def _relative(path: Path) -> str:
    try:
        return str(path.resolve().relative_to(REPO_ROOT))
    except ValueError:
        return str(path)


def _utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def _load_report(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def _namespace_for(report: dict[str, Any]) -> str:
    track = str(report.get("track", ""))
    result_type = str(report.get("result_type", ""))
    if track == TRACK and result_type == "formal":
        return "aligned_main"
    if track == TRACK and result_type == "diagnostic":
        return "aligned_diagnostic"
    if track == TRACK and result_type == "smoke_only":
        return "aligned_smoke"
    if track == "doc2dial_gold_retrieval_offline":
        return "doc2dial_retrieval_offline"
    if track == "studentaid_single_domain_generation":
        return "studentaid_generation_preference"
    if track == "legacy_curated_runtime":
        return "legacy_curated_runtime"
    return "unknown"


def validate_report(path: Path) -> dict[str, Any]:
    report = _load_report(path)
    rejection_reasons: list[str] = []
    normalized_path = _relative(path).replace("\\", "/").lower()
    if "smoke" in normalized_path:
        rejection_reasons.append("smoke_path_not_promotable")
    missing_report_fields = sorted(REQUIRED_REPORT_FIELDS - set(report))
    if missing_report_fields:
        rejection_reasons.extend(f"missing_report_field:{field}" for field in missing_report_fields)
    if report.get("schema_version") != "eval_report_v1":
        rejection_reasons.append("schema_version_not_eval_report_v1")
    if report.get("track") != TRACK:
        rejection_reasons.append("track_not_doc2dial_aligned_runtime")
    if report.get("domain_set_id") != DOMAIN_SET_ID:
        rejection_reasons.append("domain_set_id_not_doc2dial_aligned_v1")
    if report.get("result_type") != "formal":
        rejection_reasons.append("non_formal_result_type")

    metrics = list(report.get("metrics", []) or [])
    if not metrics:
        rejection_reasons.append("missing_metrics")
    missing_metric_fields: list[str] = []
    for metric in metrics:
        missing = sorted(REQUIRED_METRIC_FIELDS - set(metric))
        for field in missing:
            missing_metric_fields.append(f"{metric.get('metric_name', 'unknown')}:{field}")
    if missing_metric_fields:
        rejection_reasons.extend(f"missing_metric_field:{item}" for item in missing_metric_fields)

    ingestion = report.get("ingestion") or {}
    if ingestion.get("ingestion_status") not in {"ready_for_scorecard_ingestion", "not_ingestable"}:
        rejection_reasons.append("invalid_ingestion_status")
    if ingestion.get("ingestion_status") == "not_ingestable":
        rejection_reasons.append("report_declares_not_ingestable")

    namespace = _namespace_for(report)
    if namespace != "aligned_main":
        rejection_reasons.append(f"namespace_not_aligned_main:{namespace}")

    return {
        "report_path": _relative(path),
        "run_id": str(report.get("run_id", "")),
        "track": str(report.get("track", "")),
        "domain_set_id": str(report.get("domain_set_id", "")),
        "result_type": str(report.get("result_type", "")),
        "runtime_profile": str(report.get("runtime_profile", "")),
        "case_set_id": str(report.get("case_set_id", "")),
        "scorecard_namespace": namespace,
        "metric_count": len(metrics),
        "metric_names": [str(metric.get("metric_name", "")) for metric in metrics],
        "accepted": not rejection_reasons,
        "rejection_reasons": rejection_reasons,
    }


def build_manifest(report_paths: list[Path]) -> dict[str, Any]:
    validations = [validate_report(path) for path in report_paths]
    accepted = [row for row in validations if row["accepted"]]
    rejected = [row for row in validations if not row["accepted"]]
    return {
        "schema_version": "scorecard_ingestion_manifest_v1",
        "created_at": _utc_now(),
        "track": TRACK,
        "domain_set_id": DOMAIN_SET_ID,
        "target_scorecard_namespace": "aligned_main",
        "details_are_not_ingested": True,
        "cases_are_not_ingested": True,
        "accepted_report_count": len(accepted),
        "rejected_report_count": len(rejected),
        "accepted_reports": accepted,
        "rejected_reports": rejected,
        "ingestion_boundary": {
            "direct_inputs": ["eval_report_v1 report.json"],
            "non_inputs": ["cases jsonl", "predictions jsonl", "details jsonl", "scores jsonl"],
            "notes": "This manifest validates report readiness only; it does not write to G05.",
        },
    }


def _yaml_scalar(value: Any) -> str:
    if value is None:
        return "null"
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, (int, float)):
        return str(value)
    text = str(value)
    escaped = text.replace("\\", "\\\\").replace('"', '\\"')
    return f'"{escaped}"'


def _yaml_lines(value: Any, indent: int = 0) -> list[str]:
    pad = " " * indent
    if isinstance(value, dict):
        lines: list[str] = []
        for key, item in value.items():
            if isinstance(item, (dict, list)):
                lines.append(f"{pad}{key}:")
                lines.extend(_yaml_lines(item, indent + 2))
            else:
                lines.append(f"{pad}{key}: {_yaml_scalar(item)}")
        return lines
    if isinstance(value, list):
        lines = []
        for item in value:
            if isinstance(item, (dict, list)):
                lines.append(f"{pad}-")
                lines.extend(_yaml_lines(item, indent + 2))
            else:
                lines.append(f"{pad}- {_yaml_scalar(item)}")
        return lines
    return [f"{pad}{_yaml_scalar(value)}"]


def write_manifest_yaml(path: Path, manifest: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(_yaml_lines(manifest)) + "\n", encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description="Validate eval_report_v1 files for scorecard ingestion readiness.")
    parser.add_argument("--reports", nargs="+", required=True)
    parser.add_argument("--output", default="reports/experiments/aligned_scorecard_ingestion_manifest_v1.yaml")
    args = parser.parse_args()

    manifest = build_manifest([repo_path(path) for path in args.reports])
    write_manifest_yaml(repo_path(args.output), manifest)
    print(
        json.dumps(
            {
                "output": str(repo_path(args.output).relative_to(REPO_ROOT)),
                "accepted_report_count": manifest["accepted_report_count"],
                "rejected_report_count": manifest["rejected_report_count"],
            },
            ensure_ascii=False,
            indent=2,
            sort_keys=True,
        )
    )


if __name__ == "__main__":
    main()
