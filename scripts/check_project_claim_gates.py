"""Check high-level project claim gates from generated verification JSON files."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any


def _read_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def _latest_report(reports_dir: Path, pattern: str) -> Path | None:
    matches = sorted(reports_dir.glob(pattern))
    return matches[-1] if matches else None


def _latest_gpu_smoke_report(reports_dir: Path) -> Path | None:
    matches = [
        path
        for path in reports_dir.glob("llamafactory_gpu_smoke_*.json")
        if "evidence_check" not in path.name
    ]
    return sorted(matches)[-1] if matches else None


def _expect(errors: list[str], label: str, actual: Any, expected: Any) -> None:
    if actual != expected:
        errors.append(f"{label}: expected {expected!r}, got {actual!r}")


def check(reports_dir: Path) -> dict[str, Any]:
    gpu_smoke_path = _latest_gpu_smoke_report(reports_dir)
    if gpu_smoke_path is None:
        gpu_smoke = {}
    else:
        gpu_smoke = _read_json(gpu_smoke_path)
    gpu_smoke_evidence_path = _latest_report(reports_dir, "llamafactory_gpu_smoke_evidence_check_*.json")
    gpu_smoke_evidence = _read_json(gpu_smoke_evidence_path) if gpu_smoke_evidence_path else {}

    sample10_summary = _read_json(reports_dir / "manual_quality_review_sample10_summary_v1.json")
    sample10_validation = _read_json(reports_dir / "manual_quality_review_sample10_validation_v1.json")
    sample10_provenance = _read_json(reports_dir / "manual_quality_review_sample10_provenance_check_v1.json")
    sample10_subset = _read_json(reports_dir / "manual_quality_review_sample10_subset_consistency_v1.json")
    full_pack_sources = _read_json(reports_dir / "manual_quality_review_pack_source_consistency_v1.json")
    manual_full = _read_json(reports_dir / "manual_quality_review_summary_v1.json")
    manual_full_validation = _read_json(reports_dir / "manual_quality_review_validation_v1.json")
    manual_full_provenance = _read_json(reports_dir / "manual_quality_review_full48_provenance_check_v1.json")
    environment_manifest_path = _latest_report(reports_dir, "environment_manifest_consistency_*.json")
    environment_manifest = _read_json(environment_manifest_path) if environment_manifest_path else {}
    env_repro_claim_policy_path = _latest_report(reports_dir, "environment_reproducibility_claim_policy_*.json")
    env_repro_claim_policy = _read_json(env_repro_claim_policy_path) if env_repro_claim_policy_path else {}
    env_manifest_alignment_path = _latest_report(reports_dir, "llamafactory_env_manifest_alignment_*.json")
    env_manifest_alignment = _read_json(env_manifest_alignment_path) if env_manifest_alignment_path else {}
    historical_gpu_env_alignment_path = _latest_report(
        reports_dir,
        "llamafactory_historical_gpu_env_manifest_alignment_*.json",
    )
    historical_gpu_env_alignment = (
        _read_json(historical_gpu_env_alignment_path) if historical_gpu_env_alignment_path else {}
    )
    cuda_alignment_plan_path = _latest_report(reports_dir, "llamafactory_cuda_alignment_plan_*.json")
    cuda_alignment_plan = _read_json(cuda_alignment_plan_path) if cuda_alignment_plan_path else {}
    env_boundary_regression_path = _latest_report(reports_dir, "llamafactory_env_boundary_regression_*.json")
    env_boundary_regression = _read_json(env_boundary_regression_path) if env_boundary_regression_path else {}
    langchain_local_model_path = _latest_report(reports_dir, "langchain_local_model_gate_*.json")
    langchain_local_model = _read_json(langchain_local_model_path) if langchain_local_model_path else {}
    goal_gap_classification_path = _latest_report(reports_dir, "goal_gap_classification_*.json")
    goal_gap_classification = _read_json(goal_gap_classification_path) if goal_gap_classification_path else {}

    errors: list[str] = []
    warnings: list[str] = []

    _expect(errors, "sample10 summary status", sample10_summary.get("status"), "manual_gate_passed")
    _expect(errors, "sample10 fully_scored_rows", sample10_summary.get("fully_scored_rows"), 10)
    _expect(
        errors,
        "sample10 validation status",
        sample10_validation.get("status"),
        "complete_valid_review_values",
    )
    _expect(errors, "sample10 provenance check", sample10_provenance.get("status"), "PASS")
    _expect(errors, "sample10 subset consistency", sample10_subset.get("status"), "PASS")
    _expect(errors, "full manual review summary status", manual_full.get("status"), "manual_gate_passed")
    _expect(errors, "full manual review fully_scored_rows", manual_full.get("fully_scored_rows"), 48)
    _expect(
        errors,
        "full manual review validation status",
        manual_full_validation.get("status"),
        "complete_valid_review_values",
    )
    _expect(errors, "full manual review rows_with_provenance", manual_full_validation.get("rows_with_provenance"), 48)
    _expect(errors, "full manual review provenance check", manual_full_provenance.get("status"), "PASS")
    _expect(errors, "full pack source consistency", full_pack_sources.get("status"), "PASS")
    _expect(errors, "gpu smoke status", gpu_smoke.get("status"), "pass")
    _expect(errors, "gpu smoke sft status", gpu_smoke.get("sft", {}).get("status"), "pass")
    _expect(errors, "gpu smoke dpo status", gpu_smoke.get("dpo", {}).get("status"), "pass")
    _expect(errors, "gpu smoke evidence gate", gpu_smoke_evidence.get("status"), "PASS")
    _expect(errors, "environment manifest consistency", environment_manifest.get("status"), "PASS")
    _expect(
        errors,
        "environment manifest boundary separation",
        environment_manifest.get("checks", {}).get("boundary_separated"),
        True,
    )
    _expect(errors, "environment reproducibility claim policy", env_repro_claim_policy.get("status"), "PASS")
    if env_repro_claim_policy.get("reproducibility_level") not in {
        "claim_safe_with_dedicated_cuda_boundary",
        "dedicated_cuda_ready",
    }:
        errors.append(
            "environment reproducibility level is not claim-safe: "
            f"{env_repro_claim_policy.get('reproducibility_level')!r}"
        )
    _expect(errors, "LlamaFactory env manifest alignment status", env_manifest_alignment.get("status"), "PASS")
    if env_manifest_alignment.get("alignment_status") not in {
        "aligned_cuda_target",
        "known_cuda_torch_mismatch",
    }:
        errors.append(
            "LlamaFactory env manifest alignment is neither aligned nor the known CUDA torch mismatch: "
            f"{env_manifest_alignment.get('alignment_status')!r}"
        )
    _expect(
        errors,
        "Historical GPU env manifest alignment status",
        historical_gpu_env_alignment.get("status"),
        "PASS",
    )
    _expect(
        errors,
        "Historical GPU env manifest alignment",
        historical_gpu_env_alignment.get("alignment_status"),
        "aligned_cuda_target",
    )
    _expect(
        errors,
        "Historical GPU env torch CUDA availability",
        historical_gpu_env_alignment.get("torch_runtime", {}).get("cuda_available"),
        True,
    )
    _expect(errors, "Dedicated CUDA alignment plan status", cuda_alignment_plan.get("status"), "READY_TO_ATTEMPT")
    _expect(errors, "LlamaFactory env boundary regression", env_boundary_regression.get("status"), "PASS")
    _expect(errors, "LangChain local-model gate", langchain_local_model.get("status"), "PASS")
    _expect(errors, "Goal gap classification", goal_gap_classification.get("status"), "PASS")
    if goal_gap_classification.get("remaining_work_class") not in {
        "final_documentation_sync_only",
        "none_goal_complete",
    }:
        errors.append(
            "Remaining work class: expected final_documentation_sync_only or "
            f"none_goal_complete, got {goal_gap_classification.get('remaining_work_class')!r}"
        )
    _expect(
        errors,
        "LangChain local-model quality case count",
        langchain_local_model.get("quality_bundle", {}).get("case_count"),
        32,
    )
    if langchain_local_model.get("manual_review_link", {}).get("linked_rows", 0) <= 0:
        errors.append("LangChain local-model predictions are not linked from manual review pack")

    if manual_full.get("fully_scored_rows") == 0:
        warnings.append("full manual review pack is structurally ready but not scored")
    if manual_full_validation.get("status") == "incomplete_no_review_values":
        warnings.append("full manual review validation is incomplete by design")
    if "assistant_assisted_source_check_2026-05-08" in manual_full.get("provenance_counts", {}):
        warnings.append("full manual review is assistant-assisted source-check, not independent human expert review")

    return {
        "reports_dir": str(reports_dir),
        "gpu_smoke_report": str(gpu_smoke_path) if gpu_smoke_path else "",
        "gpu_smoke_evidence_report": str(gpu_smoke_evidence_path) if gpu_smoke_evidence_path else "",
        "environment_manifest_report": str(environment_manifest_path) if environment_manifest_path else "",
        "environment_reproducibility_claim_policy_report": str(env_repro_claim_policy_path)
        if env_repro_claim_policy_path
        else "",
        "env_manifest_alignment_report": str(env_manifest_alignment_path) if env_manifest_alignment_path else "",
        "historical_gpu_env_manifest_alignment_report": str(historical_gpu_env_alignment_path)
        if historical_gpu_env_alignment_path
        else "",
        "cuda_alignment_plan_report": str(cuda_alignment_plan_path) if cuda_alignment_plan_path else "",
        "env_boundary_regression_report": str(env_boundary_regression_path) if env_boundary_regression_path else "",
        "langchain_local_model_report": str(langchain_local_model_path) if langchain_local_model_path else "",
        "goal_gap_classification_report": str(goal_gap_classification_path) if goal_gap_classification_path else "",
        "errors": errors,
        "warnings": warnings,
        "status": "PASS" if not errors else "FAIL",
    }


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reports-dir", default="reports")
    parser.add_argument("--json-out", default="")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    payload = check(Path(args.reports_dir))
    if args.json_out:
        output = Path(args.json_out)
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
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
