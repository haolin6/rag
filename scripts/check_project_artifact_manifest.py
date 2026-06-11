"""Validate that the project artifact hash manifest covers required files."""

from __future__ import annotations

import argparse
import json
from datetime import date
from pathlib import Path
from typing import Any


def _required_files() -> list[str]:
    today = date.today().isoformat()
    return [
        "requirements.txt",
        "requirements-runtime.txt",
        "environment-llamafactory-train.yml",
        "environment-llamafactory-historical-gpu.yml",
        "configs/domains/studentaid.yaml",
        "configs/domains/ssa.yaml",
        "configs/domains/irs.yaml",
        "configs/domains/medicare.yaml",
        "data/eval/agent_dialogue_local_model_quality_v1.jsonl",
        "data/eval/agent_dialogue_boundary_paraphrase_v1.jsonl",
        "src/eval/manual_review_cli.py",
        "src/eval/validate_manual_review.py",
        "src/eval/summarize_manual_review.py",
        "src/eval/build_manual_review_pack.py",
        "src/eval/build_manual_review_subset.py",
        "scripts/run_project_verification.py",
        "scripts/check_project_claim_gates.py",
        "scripts/apply_assisted_full_manual_review_labels.py",
        "scripts/check_manual_review_provenance.py",
        "scripts/check_manual_review_subset_consistency.py",
        "scripts/check_manual_review_pack_sources.py",
        "scripts/check_environment_manifest_consistency.py",
        "scripts/check_environment_reproducibility_claim_policy.py",
        "scripts/check_llamafactory_env_manifest_alignment.py",
        "scripts/build_llamafactory_cuda_alignment_plan.py",
        "scripts/build_llamafactory_cuda_alignment_attempt_report.py",
        "scripts/check_llamafactory_env_boundary_regression.py",
        "scripts/check_langchain_local_model_gate.py",
        "scripts/check_llamafactory_gpu_smoke_evidence.py",
        "scripts/build_project_artifact_manifest.py",
        "scripts/build_goal_completion_audit.py",
        "scripts/check_goal_gap_classification.py",
        "scripts/check_document_claim_staleness.py",
        f"reports/environment_manifest_consistency_{today}.json",
        f"reports/langchain_local_model_gate_{today}.json",
        f"reports/goal_completion_audit_{today}.json",
        f"reports/document_claim_staleness_{today}.json",
        f"reports/environment_reproducibility_claim_policy_{today}.json",
        f"reports/goal_gap_classification_{today}.json",
        "reports/manual_quality_review_pack_v1.csv",
        "reports/manual_quality_review_sample10_v1.csv",
        "reports/manual_quality_review_full48_label_application_v1.json",
        "reports/manual_quality_review_full48_provenance_check_v1.json",
        "reports/manual_quality_review_sample10_validation_v1.json",
        "reports/manual_quality_review_sample10_summary_v1.json",
        "reports/manual_quality_review_sample10_provenance_check_v1.json",
        "reports/manual_quality_review_sample10_subset_consistency_v1.json",
        "reports/manual_quality_review_pack_source_consistency_v1.json",
        "reports/llamafactory_gpu_smoke_2026-05-06.json",
        f"reports/llamafactory_gpu_smoke_evidence_check_{today}.json",
        f"reports/llamafactory_env_manifest_alignment_{today}.json",
        f"reports/llamafactory_historical_gpu_env_manifest_alignment_{today}.json",
        f"reports/llamafactory_cuda_alignment_plan_{today}.json",
        f"reports/llamafactory_cuda_alignment_attempt_{today}.json",
        f"reports/llamafactory_env_boundary_regression_{today}.json",
    ]


def _read_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def check(manifest: Path) -> dict[str, Any]:
    payload = _read_json(manifest)
    files = payload.get("files", {})
    required_files = _required_files()
    errors: list[str] = []

    for required_file in required_files:
        item = files.get(required_file)
        if item is None:
            errors.append(f"missing required file in manifest: {required_file}")
            continue
        if not item.get("sha256"):
            errors.append(f"missing sha256 for required file: {required_file}")
        if not isinstance(item.get("bytes"), int) or item.get("bytes", 0) <= 0:
            errors.append(f"invalid byte size for required file: {required_file}")

    return {
        "manifest": str(manifest),
        "manifest_file_count": payload.get("file_count"),
        "required_file_count": len(required_files),
        "errors": errors,
        "status": "PASS" if not errors else "FAIL",
    }


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", required=True)
    parser.add_argument("--json-out", default="")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    payload = check(Path(args.manifest))
    if args.json_out:
        output = Path(args.json_out)
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"status: {payload['status']}")
    print(f"manifest_file_count: {payload['manifest_file_count']}")
    print(f"required_file_count: {payload['required_file_count']}")
    if payload["errors"]:
        print("errors:")
        for error in payload["errors"]:
            print(f"- {error}")
        raise SystemExit(1)


if __name__ == "__main__":
    main()
