"""Build a prompt-to-artifact audit for the active project goal.

This is intentionally different from the normal verifier:

- the verifier answers "are the current checks green?"
- this audit answers "does the project goal have complete evidence?"

The expected result may be `INCOMPLETE`; that is not a script failure. It is a
planning artifact that keeps claim boundaries explicit.
"""

from __future__ import annotations

import argparse
import json
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Any


REPO_ROOT = Path(__file__).resolve().parents[1]
REPORTS_DIR = REPO_ROOT / "reports"


@dataclass
class ChecklistItem:
    requirement: str
    artifacts: list[str]
    evidence: list[str]
    status: str
    gap: str
    next_action: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "requirement": self.requirement,
            "artifacts": self.artifacts,
            "evidence": self.evidence,
            "status": self.status,
            "gap": self.gap,
            "next_action": self.next_action,
        }


def _exists(relative_path: str) -> bool:
    return (REPO_ROOT / relative_path).exists()


def _read_text(relative_path: str) -> str:
    path = REPO_ROOT / relative_path
    if not path.exists():
        return ""
    return path.read_text(encoding="utf-8", errors="replace")


def _read_json(relative_path: str) -> dict[str, Any]:
    path = REPO_ROOT / relative_path
    if not path.exists():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return {"error": "invalid_json"}


def _latest(pattern: str) -> Path | None:
    matches = sorted(REPORTS_DIR.glob(pattern))
    return matches[-1] if matches else None


def _latest_gpu_smoke_report() -> Path | None:
    matches = [
        path
        for path in REPORTS_DIR.glob("llamafactory_gpu_smoke_*.json")
        if "evidence_check" not in path.name
    ]
    return sorted(matches)[-1] if matches else None


def _rel(path: Path | None) -> str:
    if path is None:
        return ""
    return path.relative_to(REPO_ROOT).as_posix()


def _contains(relative_path: str, needles: list[str]) -> list[str]:
    text = _read_text(relative_path)
    return [needle for needle in needles if needle in text]


def _status_from_missing(required_paths: list[str]) -> tuple[str, list[str]]:
    missing = [path for path in required_paths if not _exists(path)]
    return ("verified" if not missing else "missing", missing)


def _latest_iteration_log() -> Path | None:
    logs = sorted((REPORTS_DIR / "iteration_logs").glob("iter_*.md"))
    return logs[-1] if logs else None


def build_audit() -> dict[str, Any]:
    today = date.today().isoformat()
    verifier_path = f"reports/project_verification_runner_{today}.json"
    claim_gate_path = f"reports/project_claim_gates_{today}.json"
    env_gate_path = f"reports/environment_manifest_consistency_{today}.json"
    langchain_gate_path = f"reports/langchain_local_model_gate_{today}.json"
    manifest_check_path = f"reports/project_artifact_manifest_check_{today}.json"

    verifier = _read_json(verifier_path)
    summary = verifier.get("summary", {})
    claim_gate = _read_json(claim_gate_path)
    env_gate = _read_json(env_gate_path)
    env_repro_claim_policy = _read_json(f"reports/environment_reproducibility_claim_policy_{today}.json")
    langchain_gate = _read_json(langchain_gate_path)
    manifest_check = _read_json(manifest_check_path)
    document_staleness = _read_json(f"reports/document_claim_staleness_{today}.json")
    manual_summary = _read_json("reports/manual_quality_review_summary_v1.json")
    manual_validation = _read_json("reports/manual_quality_review_validation_v1.json")
    sample10_summary = _read_json("reports/manual_quality_review_sample10_summary_v1.json")
    full_ml_preflight = _read_json(f"reports/project_verification_full_ml_preflight_{today}.json")
    cleanroom_preflight = _read_json(f"reports/llamafactory_cleanroom_preflight_{today}.json")
    gpu_smoke_evidence = _read_json(f"reports/llamafactory_gpu_smoke_evidence_check_{today}.json")
    env_manifest_alignment = _read_json(f"reports/llamafactory_env_manifest_alignment_{today}.json")
    historical_gpu_env_alignment = _read_json(
        f"reports/llamafactory_historical_gpu_env_manifest_alignment_{today}.json"
    )
    cuda_alignment_plan = _read_json(f"reports/llamafactory_cuda_alignment_plan_{today}.json")
    cuda_alignment_attempt = _read_json(f"reports/llamafactory_cuda_alignment_attempt_{today}.json")
    env_boundary_regression = _read_json(f"reports/llamafactory_env_boundary_regression_{today}.json")
    interview_demo = _read_json(f"reports/interview_demo_runner_{today}.json")
    latest_gpu_smoke_path = _latest_gpu_smoke_report()
    gpu_smoke = json.loads(latest_gpu_smoke_path.read_text(encoding="utf-8")) if latest_gpu_smoke_path else {}

    items: list[ChecklistItem] = []

    required_core_docs = [
        "docs/project_handbook.md",
        "docs/verification_matrix.md",
        "docs/interview_gap_backlog.md",
    ]
    _, missing_core_docs = _status_from_missing(required_core_docs)
    handbook_latest_markers = _contains(
        "docs/project_handbook.md",
        [
            "environment_manifest_consistency",
            "llamafactory_env_manifest_alignment",
            "llamafactory_env_boundary_regression",
            "langchain_local_model_gate",
        ],
    )
    stale_by_file = document_staleness.get("by_file", {}) if isinstance(document_staleness, dict) else {}
    handbook_stale_count = int(stale_by_file.get("docs/project_handbook.md", 0) or 0)
    core_doc_status = "verified"
    core_doc_gap = "None"
    if missing_core_docs:
        core_doc_status = "missing"
        core_doc_gap = f"Missing core docs: {missing_core_docs}"
    elif len(handbook_latest_markers) < 2 or handbook_stale_count:
        core_doc_status = "partial"
        core_doc_gap = "Core docs exist, but latest engineering gates and stale-claim fixes are not yet synced into handbook."
    items.append(
        ChecklistItem(
            requirement="Maintain handbook / verification matrix / interview backlog as the control-plane docs.",
            artifacts=required_core_docs,
            evidence=[
                f"missing={missing_core_docs}",
                f"handbook_latest_gate_markers={handbook_latest_markers}",
                f"handbook_stale_findings={handbook_stale_count}",
            ],
            status=core_doc_status,
            gap=core_doc_gap,
            next_action="When documentation work resumes, sync the latest environment and LangChain local-model gates into handbook and verification matrix.",
        )
    )

    matrix_latest_markers = _contains(
        "docs/verification_matrix.md",
        [
            "environment_manifest_consistency",
            "llamafactory_env_manifest_alignment",
            "llamafactory_env_boundary_regression",
            "langchain_local_model_gate",
        ],
    )
    matrix_stale_count = int(stale_by_file.get("docs/verification_matrix.md", 0) or 0)
    matrix_status = "verified" if len(matrix_latest_markers) >= 2 and not matrix_stale_count else "partial"
    items.append(
        ChecklistItem(
            requirement="Verification matrix maps claims to commands, reports, and boundaries.",
            artifacts=["docs/verification_matrix.md", verifier_path, claim_gate_path],
            evidence=[
                f"project_verifier={verifier.get('overall_status')}",
                f"claim_gate={claim_gate.get('status')}",
                f"matrix_latest_gate_markers={matrix_latest_markers}",
                f"matrix_stale_findings={matrix_stale_count}",
            ],
            status=matrix_status,
            gap="Verification matrix exists but does not yet mention the newest gates."
            if matrix_status == "partial"
            else "None",
            next_action="Add rows for environment_manifest_consistency and langchain_local_model_gate in the final documentation pass.",
        )
    )

    latest_log = _latest_iteration_log()
    latest_log_text = latest_log.read_text(encoding="utf-8", errors="replace") if latest_log else ""
    fixed_questions_present = all(
        phrase in latest_log_text
        for phrase in ["改了什么", "还差", "面试"]
    )
    latest_gate_logged = all(
        marker in latest_log_text
        for marker in ["environment_manifest_consistency", "langchain_local_model_gate"]
    )
    # Keep the audit robust across older mojibake logs and newer readable logs.
    fixed_question_groups = [
        ["这一步改了什么", "本轮调整", "改了什么", "個阻焚担"],
        ["距离面试要求还差什么", "距离面试还差什么", "还差什么", "剩余缺口", "珊餓"],
        ["这一步对应的学习", "学习与面试要点", "面试要点", "中編"],
    ]
    fixed_questions_present = all(
        any(phrase in latest_log_text for phrase in phrase_group)
        for phrase_group in fixed_question_groups
    )
    required_latest_log_markers = [
        "environment_manifest_consistency",
        "llamafactory_env_manifest_alignment",
        "llamafactory_env_boundary_regression",
        "langchain_local_model_gate",
    ]
    latest_gate_logged = all(marker in latest_log_text for marker in required_latest_log_markers)
    log_status = "verified" if latest_log and fixed_questions_present and latest_gate_logged else "partial"
    items.append(
        ChecklistItem(
            requirement="Each iteration log records what changed, what is still missing, and the interview learning point.",
            artifacts=["reports/iteration_logs/*.md"],
            evidence=[
                f"latest_log={_rel(latest_log)}",
                f"fixed_questions_present={fixed_questions_present}",
                f"latest_gate_logged={latest_gate_logged}",
                f"required_latest_log_markers={required_latest_log_markers}",
            ],
            status=log_status,
            gap="Iteration logs exist, but the latest engineering gates have not been logged yet."
            if log_status == "partial"
            else "None",
            next_action="After user allows final documentation, add an iteration log for the environment boundary and LangChain gate rounds.",
        )
    )

    env_status = (
        "verified"
        if env_gate.get("status") == "PASS"
        and env_repro_claim_policy.get("status") == "PASS"
        and env_repro_claim_policy.get("reproducibility_level")
        in {"claim_safe_with_dedicated_cuda_boundary", "dedicated_cuda_ready"}
        else "partial"
    )
    env_gap = (
        "None for claim-safe local reproducibility; dedicated CUDA remains an explicit cannot-claim boundary."
        if env_status == "verified"
        else "Local manifests or environment claim policy are incomplete or unsafe."
    )
    env_next_action = (
        "Use historical GPU smoke evidence and keep dedicated CUDA timeout as a boundary until a later successful alignment."
        if env_status == "verified"
        else "Fix manifest separation, environment alignment, or claim policy before using environment reproducibility claims."
    )
    items.append(
        ChecklistItem(
            requirement="Dependencies and environment manifests are reproducible and not conflated.",
            artifacts=[
                "requirements-runtime.txt",
                "requirements.txt",
                "environment-llamafactory-train.yml",
                "environment-llamafactory-historical-gpu.yml",
                env_gate_path,
                f"reports/environment_reproducibility_claim_policy_{today}.json",
                f"reports/llamafactory_env_manifest_alignment_{today}.json",
                f"reports/llamafactory_historical_gpu_env_manifest_alignment_{today}.json",
                f"reports/llamafactory_cuda_alignment_plan_{today}.json",
                f"reports/llamafactory_cuda_alignment_attempt_{today}.json",
                f"reports/llamafactory_env_boundary_regression_{today}.json",
            ],
            evidence=[
                f"environment_manifest_consistency={env_gate.get('status')}",
                f"environment_reproducibility_claim_policy={env_repro_claim_policy.get('status')}",
                f"reproducibility_level={env_repro_claim_policy.get('reproducibility_level')}",
                f"env_manifest_alignment={env_manifest_alignment.get('alignment_status')}",
                f"historical_gpu_env_alignment={historical_gpu_env_alignment.get('alignment_status')}",
                f"cuda_alignment_plan={cuda_alignment_plan.get('status')}",
                f"cuda_alignment_attempt={cuda_alignment_attempt.get('status')}",
                f"env_boundary_regression={env_boundary_regression.get('status')}",
                f"boundary_separated={env_gate.get('checks', {}).get('boundary_separated')}",
                f"training_manifest_cuda_torch_target={env_gate.get('checks', {}).get('training_manifest_cuda_torch_target')}",
                f"dedicated_training_python={env_gate.get('checks', {}).get('dedicated_training_python')}",
                f"dedicated_cuda_available={env_gate.get('checks', {}).get('dedicated_training_cuda_available')}",
                f"dedicated_cuda_readiness={env_gate.get('checks', {}).get('cuda_readiness_status')}",
                f"full_ml_preflight={full_ml_preflight.get('status')}",
                f"training_boundary={cleanroom_preflight.get('end_to_end_training_status')}",
            ],
            status=env_status,
            gap=env_gap,
            next_action=env_next_action,
        )
    )

    langchain_status = "verified" if langchain_gate.get("status") == "PASS" else "missing"
    items.append(
        ChecklistItem(
            requirement="LangChain + local-model path has explicit evidence and claim boundary.",
            artifacts=[
                "reports/langchain_local_model_smoke_2026-05-05.md",
                "reports/langchain_local_model_full_eval_2026-05-05.md",
                langchain_gate_path,
            ],
            evidence=[
                f"langchain_gate={langchain_gate.get('status')}",
                f"quality_case_count={langchain_gate.get('quality_bundle', {}).get('case_count')}",
                f"path_smoke_warning_count={len(langchain_gate.get('warnings', []))}",
            ],
            status=langchain_status,
            gap="Path-smoke bundle has warning-level generic intro answers, so only the 32-case quality bundle should be used as quality evidence.",
            next_action="Do not claim the 10-case path smoke as quality evidence; use it only for path execution.",
        )
    )

    architecture_paths = [
        "docs/unified_architecture.md",
        "docs/public_service_routed_agent_demo.md",
    ]
    _, missing_architecture = _status_from_missing(architecture_paths)
    architecture_status = "verified" if not missing_architecture else "missing"
    items.append(
        ChecklistItem(
            requirement="Unified architecture explains training loop plus four-domain routed-agent expansion.",
            artifacts=architecture_paths,
            evidence=[f"missing={missing_architecture}"],
            status=architecture_status,
            gap="None" if architecture_status == "verified" else f"Missing: {missing_architecture}",
            next_action="In final doc pass, ensure the architecture references the newest gates without changing the engineering claim.",
        )
    )

    boundary_paths = [
        "docs/routed_agent_boundary_cases.md",
        "docs/routed_agent_failure_notes.md",
        "data/eval/agent_dialogue_boundary_paraphrase_v1.jsonl",
        "reports/interview_demo_boundary_paraphrase_report.csv",
    ]
    _, missing_boundary = _status_from_missing(boundary_paths)
    boundary_status = "verified" if not missing_boundary and interview_demo.get("overall_status") == "passed" else "partial"
    items.append(
        ChecklistItem(
            requirement="Boundary and failure cases are represented in eval/demo evidence.",
            artifacts=boundary_paths,
            evidence=[
                f"missing={missing_boundary}",
                f"interview_demo_status={interview_demo.get('overall_status')}",
            ],
            status=boundary_status,
            gap="None" if boundary_status == "verified" else "Boundary artifacts or demo status are incomplete.",
            next_action="Keep adding failure cases only if they expose a new claim boundary; avoid expanding cases without interview value.",
        )
    )

    interview_paths = [
        "reports/interview/30秒版项目介绍.md",
        "reports/interview/90秒版项目介绍.md",
        "reports/interview/3分钟版项目讲稿.md",
        "reports/interview/5分钟现场演示脚本.md",
        "reports/interview/面试Q&A.md",
        "reports/interview/claim_boundary_cheat_sheet.md",
    ]
    _, missing_interview = _status_from_missing(interview_paths)
    interview_markers = _contains(
        "reports/interview/claim_boundary_cheat_sheet.md",
        [
            "langchain_local_model_gate",
            "environment_manifest_consistency",
            "llamafactory_env_manifest_alignment",
            "llamafactory_env_boundary_regression",
        ],
    )
    interview_stale_count = sum(
        int(stale_by_file.get(path, 0) or 0)
        for path in [
            "reports/interview/claim_boundary_cheat_sheet.md",
            "reports/interview/5分钟现场演示脚本.md",
            "reports/interview/面试Q&A.md",
        ]
    )
    interview_status = "verified"
    interview_gap = "None"
    if missing_interview:
        interview_status = "missing"
        interview_gap = f"Missing interview outputs: {missing_interview}"
    elif len(interview_markers) < 2 or interview_stale_count:
        interview_status = "partial"
        interview_gap = "Interview materials exist, but latest engineering gates and stale-claim fixes are not yet synced."
    items.append(
        ChecklistItem(
            requirement="Interview materials exist and stay consistent with verified claims.",
            artifacts=interview_paths,
            evidence=[
                f"missing={missing_interview}",
                f"claim_boundary_latest_gate_markers={interview_markers}",
                f"interview_stale_findings={interview_stale_count}",
            ],
            status=interview_status,
            gap=interview_gap,
            next_action="When final整理 begins, update pitch/Q&A/claim-boundary sheet from the latest gates.",
        )
    )

    evidence_status = (
        "verified"
        if verifier.get("overall_status") == "passed"
        and claim_gate.get("status") == "PASS"
        and manifest_check.get("status") == "PASS"
        else "partial"
    )
    items.append(
        ChecklistItem(
            requirement="Evidence traceability has a verifier, claim gate, and artifact hash manifest.",
            artifacts=[verifier_path, claim_gate_path, manifest_check_path],
            evidence=[
                f"verifier={verifier.get('overall_status')}",
                f"claim_gate={claim_gate.get('status')}",
                f"manifest_check={manifest_check.get('status')}",
                f"manifest_required_file_count={manifest_check.get('required_file_count')}",
            ],
            status=evidence_status,
            gap="None" if evidence_status == "verified" else "One or more traceability gates failed or are missing.",
            next_action="Keep this as the main engineering control plane; do not treat it as proof of unresolved heavy boundaries.",
        )
    )

    manual_status = "partial"
    full_provenance = manual_summary.get("provenance_counts", {}).get(
        "assistant_assisted_source_check_2026-05-08",
        0,
    )
    if (
        manual_summary.get("fully_scored_rows", 0) >= 48
        and manual_validation.get("status") == "complete_valid_review_values"
        and full_provenance >= 48
    ):
        manual_status = "verified"
    manual_gap = (
        "None for full-pack assisted source-check; this is still not independent human expert review."
        if manual_status == "verified"
        else "Only sample10 has assistant-assisted source-check review; full 48-row pack remains unscored."
    )
    items.append(
        ChecklistItem(
            requirement="Manual/assisted answer quality review is claim-safe.",
            artifacts=[
                "reports/manual_quality_review_pack_v1.csv",
                "reports/manual_quality_review_sample10_v1.csv",
                "reports/manual_quality_review_sample10_summary_v1.json",
                "reports/manual_quality_review_summary_v1.json",
            ],
            evidence=[
                f"sample10_status={sample10_summary.get('status')}",
                f"sample10_rows={sample10_summary.get('fully_scored_rows')}",
                f"full_pack_status={manual_summary.get('status')}",
                f"full_pack_rows={manual_summary.get('fully_scored_rows')}",
                f"full_pack_provenance_rows={full_provenance}",
            ],
            status=manual_status,
            gap=manual_gap,
            next_action="Either keep claim limited to sample10, or complete full-pack review with explicit provenance.",
        )
    )

    training_evidence_verified = (
        gpu_smoke.get("status") == "pass"
        and gpu_smoke_evidence.get("status") == "PASS"
        and gpu_smoke.get("sft", {}).get("status") == "pass"
        and gpu_smoke.get("dpo", {}).get("status") == "pass"
        and historical_gpu_env_alignment.get("status") == "PASS"
        and historical_gpu_env_alignment.get("alignment_status") == "aligned_cuda_target"
        and env_boundary_regression.get("status") == "PASS"
    )
    training_status = "verified" if training_evidence_verified else "partial"
    training_gap = (
        "None for historical GPU SFT/DPO smoke claims; dedicated clean-room CUDA remains tracked under environment reproducibility."
        if training_evidence_verified
        else "Historical GPU SFT/DPO smoke evidence or its environment snapshot is incomplete."
    )
    training_next_action = (
        "Keep claims limited to historical GPU smoke unless dedicated clean-room CUDA is later aligned and rerun."
        if training_evidence_verified
        else "Restore GPU smoke evidence, historical env alignment, or boundary regression before claiming training smoke evidence."
    )
    items.append(
        ChecklistItem(
            requirement="Training evidence covers SFT/DPO/tool-router claims without overstating RL or clean-room training.",
            artifacts=[
                "reports/llamafactory_gpu_smoke_2026-05-06.json",
                f"reports/llamafactory_gpu_smoke_evidence_check_{today}.json",
                "environment-llamafactory-historical-gpu.yml",
                "scripts/run_doc2dial_smoke_sft.ps1",
                "scripts/run_preference_dpo_smoke.ps1",
            ],
            evidence=[
                f"gpu_smoke={gpu_smoke.get('status')}",
                f"gpu_smoke_evidence={gpu_smoke_evidence.get('status')}",
                f"env_manifest_alignment={env_manifest_alignment.get('alignment_status')}",
                f"historical_gpu_env_alignment={historical_gpu_env_alignment.get('alignment_status')}",
                f"env_boundary_regression={env_boundary_regression.get('status')}",
                f"sft_smoke={gpu_smoke.get('sft', {}).get('status')}",
                f"dpo_smoke={gpu_smoke.get('dpo', {}).get('status')}",
                f"cleanroom_boundary={cleanroom_preflight.get('end_to_end_training_status')}",
            ],
            status=training_status,
            gap=training_gap,
            next_action=training_next_action,
        )
    )

    status_counts: dict[str, int] = {}
    for item in items:
        status_counts[item.status] = status_counts.get(item.status, 0) + 1

    open_gaps = [item.to_dict() for item in items if item.status != "verified"]
    overall_status = "COMPLETE" if not open_gaps else "INCOMPLETE"
    return {
        "generated_date": today,
        "objective": (
            "Make the LLM training plus four-domain routed-agent project interview-ready, "
            "evidence-traceable, and environment-reproducible."
        ),
        "overall_status": overall_status,
        "status_counts": status_counts,
        "checklist": [item.to_dict() for item in items],
        "open_gaps": open_gaps,
        "completion_decision": (
            "Do not mark the goal complete while any checklist item is not verified."
            if open_gaps
            else "All checklist items are verified."
        ),
    }


def _write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def _write_markdown(path: Path, payload: dict[str, Any]) -> None:
    lines = [
        "# Goal Completion Audit",
        "",
        f"Generated date: {payload['generated_date']}",
        f"Overall status: `{payload['overall_status']}`",
        f"Completion decision: {payload['completion_decision']}",
        "",
        "## Status Counts",
        "",
        "| Status | Count |",
        "| --- | --- |",
    ]
    for status, count in sorted(payload["status_counts"].items()):
        lines.append(f"| `{status}` | `{count}` |")

    lines.extend(["", "## Prompt-To-Artifact Checklist", ""])
    for index, item in enumerate(payload["checklist"], start=1):
        lines.extend(
            [
                f"### {index}. {item['requirement']}",
                "",
                f"- Status: `{item['status']}`",
                f"- Gap: {item['gap']}",
                f"- Next action: {item['next_action']}",
                "",
                "Artifacts:",
                "",
            ]
        )
        lines.extend(f"- `{artifact}`" for artifact in item["artifacts"])
        lines.extend(["", "Evidence:", ""])
        lines.extend(f"- {evidence}" for evidence in item["evidence"])
        lines.append("")

    lines.extend(["## Open Gaps", ""])
    if payload["open_gaps"]:
        for item in payload["open_gaps"]:
            lines.append(f"- `{item['status']}`: {item['requirement']} -> {item['gap']}")
    else:
        lines.append("- None")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    today = date.today().isoformat()
    parser.add_argument("--json-out", default=f"reports/goal_completion_audit_{today}.json")
    parser.add_argument("--report-out", default=f"reports/goal_completion_audit_{today}.md")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    payload = build_audit()
    _write_json(REPO_ROOT / args.json_out, payload)
    _write_markdown(REPO_ROOT / args.report_out, payload)
    print(f"overall_status: {payload['overall_status']}")
    print(f"open_gaps: {len(payload['open_gaps'])}")
    print(f"wrote markdown report to {args.report_out}")
    print(f"wrote json report to {args.json_out}")


if __name__ == "__main__":
    main()
