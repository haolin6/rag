"""Run the project-level non-heavy verification suite.

This runner is a control plane for evidence collection. It intentionally avoids
heavy LlamaFactory SFT/DPO training and records that boundary explicitly.
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
from dataclasses import asdict, dataclass
from datetime import date
from pathlib import Path
from typing import Any


REPO_ROOT = Path(__file__).resolve().parents[1]
REPORTS_DIR = REPO_ROOT / "reports"


@dataclass
class CommandStep:
    name: str
    command: list[str]
    returncode: int
    elapsed_seconds: float
    stdout: str
    stderr: str

    @property
    def passed(self) -> bool:
        return self.returncode == 0


def _format_command(command: list[str]) -> str:
    return subprocess.list2cmdline(command)


def _shorten(text: str, max_chars: int = 3000) -> str:
    if len(text) <= max_chars:
        return text
    return text[:max_chars] + "\n...[truncated]..."


def _run_command(name: str, command: list[str], timeout_seconds: int) -> CommandStep:
    started = time.perf_counter()
    env = os.environ.copy()
    env["PYTHONIOENCODING"] = "utf-8"
    completed = subprocess.run(
        command,
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=timeout_seconds,
        env=env,
    )
    return CommandStep(
        name=name,
        command=command,
        returncode=completed.returncode,
        elapsed_seconds=time.perf_counter() - started,
        stdout=completed.stdout,
        stderr=completed.stderr,
    )


def _latest_report(pattern: str) -> Path | None:
    matches = sorted(REPORTS_DIR.glob(pattern))
    return matches[-1] if matches else None


def _latest_gpu_smoke_report() -> Path | None:
    matches = [
        path
        for path in REPORTS_DIR.glob("llamafactory_gpu_smoke_*.json")
        if "evidence_check" not in path.name
    ]
    return sorted(matches)[-1] if matches else None


def _latest_gpu_smoke_markdown_report() -> Path | None:
    matches = [
        path
        for path in REPORTS_DIR.glob("llamafactory_gpu_smoke_*.md")
        if "evidence_check" not in path.name
    ]
    return sorted(matches)[-1] if matches else None


def _relative_to_repo(path: Path) -> str:
    return str(path.relative_to(REPO_ROOT)).replace("\\", "/")


def _artifact_checks() -> list[dict[str, Any]]:
    today = date.today().isoformat()
    latest_gpu_smoke_md = _latest_gpu_smoke_markdown_report()
    latest_gpu_smoke_json = _latest_gpu_smoke_report()
    paths = [
        "requirements-runtime.txt",
        "requirements.txt",
        "environment-llamafactory-train.yml",
        "environment-llamafactory-historical-gpu.yml",
        "docs/environment_reproducibility.md",
        "docs/project_handbook.md",
        "docs/verification_matrix.md",
        "docs/interview_gap_backlog.md",
        "docs/unified_architecture.md",
        "docs/manual_quality_review_protocol.md",
        "docs/manual_quality_review_handoff.md",
        "docs/manual_quality_review_sample10_quickstart.md",
        "docs/llamafactory_training_smoke_plan.md",
        "scripts/apply_assisted_full_manual_review_labels.py",
        "src/eval/manual_review_cli.py",
        "scripts/check_environment_manifest_consistency.py",
        "scripts/check_environment_reproducibility_claim_policy.py",
        "scripts/check_langchain_local_model_gate.py",
        "scripts/check_llamafactory_env_manifest_alignment.py",
        "scripts/build_llamafactory_cuda_alignment_plan.py",
        "scripts/build_llamafactory_cuda_alignment_attempt_report.py",
        "scripts/check_llamafactory_gpu_smoke_evidence.py",
        "scripts/check_llamafactory_env_boundary_regression.py",
        "scripts/check_manual_review_provenance.py",
        "scripts/check_manual_review_subset_consistency.py",
        "scripts/check_manual_review_pack_sources.py",
        "scripts/check_manual_review_preservation.py",
        "scripts/check_project_claim_gates.py",
        "scripts/build_project_artifact_manifest.py",
        "scripts/check_project_artifact_manifest.py",
        "scripts/build_goal_completion_audit.py",
        "scripts/check_goal_gap_classification.py",
        "scripts/check_document_claim_staleness.py",
        "scripts/run_doc2dial_smoke_sft.ps1",
        "scripts/run_preference_dpo_smoke.ps1",
        "reports/interview/5分钟现场演示脚本.md",
        "reports/interview/english_resume_and_pitch.md",
        "reports/interview/claim_boundary_cheat_sheet.md",
        "reports/manual_quality_review_pack_v1.csv",
        "reports/manual_quality_review_summary_v1.md",
        "reports/manual_quality_review_validation_v1.md",
        "reports/manual_quality_review_validation_v1.json",
        "reports/manual_quality_review_pack_source_consistency_v1.json",
        "reports/manual_quality_review_preservation_check_v1.json",
        "reports/manual_quality_review_full48_label_application_v1.md",
        "reports/manual_quality_review_full48_label_application_v1.json",
        "reports/manual_quality_review_full48_provenance_check_v1.json",
        f"reports/project_claim_gates_{today}.json",
        f"reports/project_artifact_manifest_{today}.json",
        f"reports/project_artifact_manifest_check_{today}.json",
        f"reports/goal_completion_audit_{today}.md",
        f"reports/goal_completion_audit_{today}.json",
        f"reports/goal_gap_classification_{today}.md",
        f"reports/goal_gap_classification_{today}.json",
        f"reports/document_claim_staleness_{today}.md",
        f"reports/document_claim_staleness_{today}.json",
        "reports/manual_quality_review_sample10_v1.csv",
        "reports/manual_quality_review_sample10_form_v1.md",
        "reports/manual_quality_review_sample10_validation_v1.md",
        "reports/manual_quality_review_sample10_validation_v1.json",
        "reports/manual_quality_review_sample10_summary_v1.md",
        "reports/manual_quality_review_sample10_provenance_check_v1.json",
        "reports/manual_quality_review_sample10_subset_consistency_v1.json",
        f"reports/interview_demo_runner_{today}.md",
        f"reports/llamafactory_cleanroom_preflight_{today}.md",
        f"reports/llamafactory_training_env_options_{today}.md",
        f"reports/llamafactory_training_env_manifest_check_{today}.md",
        f"reports/llamafactory_training_env_verify_{today}.md",
        f"reports/llamafactory_training_env_verify_{today}.json",
        f"reports/llamafactory_training_cuda_readiness_{today}.md",
        f"reports/llamafactory_training_cuda_readiness_{today}.json",
        f"reports/llamafactory_env_manifest_alignment_{today}.md",
        f"reports/llamafactory_env_manifest_alignment_{today}.json",
        f"reports/llamafactory_historical_gpu_env_manifest_alignment_{today}.md",
        f"reports/llamafactory_historical_gpu_env_manifest_alignment_{today}.json",
        f"reports/llamafactory_cuda_alignment_plan_{today}.md",
        f"reports/llamafactory_cuda_alignment_plan_{today}.json",
        f"reports/llamafactory_cuda_alignment_attempt_{today}.md",
        f"reports/llamafactory_cuda_alignment_attempt_{today}.json",
        f"reports/llamafactory_gpu_smoke_evidence_check_{today}.md",
        f"reports/llamafactory_gpu_smoke_evidence_check_{today}.json",
        f"reports/llamafactory_env_boundary_regression_{today}.md",
        f"reports/llamafactory_env_boundary_regression_{today}.json",
        f"reports/environment_manifest_consistency_{today}.md",
        f"reports/environment_manifest_consistency_{today}.json",
        f"reports/environment_reproducibility_claim_policy_{today}.md",
        f"reports/environment_reproducibility_claim_policy_{today}.json",
        f"reports/langchain_local_model_gate_{today}.md",
        f"reports/langchain_local_model_gate_{today}.json",
        _relative_to_repo(latest_gpu_smoke_md)
        if latest_gpu_smoke_md
        else f"reports/llamafactory_gpu_smoke_{today}.md",
        _relative_to_repo(latest_gpu_smoke_json)
        if latest_gpu_smoke_json
        else f"reports/llamafactory_gpu_smoke_{today}.json",
        "repos/LlamaFactory/pyproject.toml",
        "repos/tau2-bench",
    ]
    checks: list[dict[str, Any]] = []
    for relative_path in paths:
        path = REPO_ROOT / relative_path
        checks.append(
            {
                "path": relative_path,
                "exists": path.exists(),
                "type": "directory" if path.is_dir() else "file",
            }
        )
    return checks


def _build_steps(args: argparse.Namespace) -> list[tuple[str, list[str], int]]:
    python = args.python
    llamafactory_python = args.llamafactory_python
    today = date.today().isoformat()
    return [
        (
            "compile_sources",
            [python, "-m", "compileall", "src", "scripts"],
            120,
        ),
        (
            "full_ml_preflight",
            [
                python,
                "scripts/verify_full_ml_env.py",
                "--workspace",
                ".",
                "--requirements",
                "requirements.txt",
                "--report-out",
                str(REPORTS_DIR / f"project_verification_full_ml_preflight_{today}.md"),
                "--json-out",
                str(REPORTS_DIR / f"project_verification_full_ml_preflight_{today}.json"),
            ],
            180,
        ),
        (
            "llamafactory_cleanroom_preflight",
            [
                python,
                "scripts/assess_llamafactory_cleanroom.py",
                "--report-out",
                str(REPORTS_DIR / f"llamafactory_cleanroom_preflight_{today}.md"),
                "--json-out",
                str(REPORTS_DIR / f"llamafactory_cleanroom_preflight_{today}.json"),
            ],
            120,
        ),
        (
            "llamafactory_training_env_options",
            [
                python,
                "scripts/assess_training_env_options.py",
                "--report-out",
                str(REPORTS_DIR / f"llamafactory_training_env_options_{today}.md"),
                "--json-out",
                str(REPORTS_DIR / f"llamafactory_training_env_options_{today}.json"),
            ],
            120,
        ),
        (
            "llamafactory_training_env_manifest_check",
            [
                python,
                "scripts/validate_training_env_manifest.py",
                "--manifest",
                "environment-llamafactory-train.yml",
                "--report-out",
                str(REPORTS_DIR / f"llamafactory_training_env_manifest_check_{today}.md"),
                "--json-out",
                str(REPORTS_DIR / f"llamafactory_training_env_manifest_check_{today}.json"),
            ],
            120,
        ),
        (
            "parse_llamafactory_smoke_scripts",
            [
                "powershell.exe",
                "-NoProfile",
                "-Command",
                (
                    "$null = [scriptblock]::Create((Get-Content -Raw -Encoding UTF8 "
                    "'scripts\\run_doc2dial_smoke_sft.ps1')); "
                    "$null = [scriptblock]::Create((Get-Content -Raw -Encoding UTF8 "
                    "'scripts\\run_preference_dpo_smoke.ps1')); "
                    "'POWERSHELL_SMOKE_SCRIPTS_PARSE_OK'"
                ),
            ],
            120,
        ),
        (
            "llamafactory_training_env_verify",
            [
                python,
                "scripts/verify_llamafactory_training_env.py",
                "--python",
                llamafactory_python,
                "--report-out",
                str(REPORTS_DIR / f"llamafactory_training_env_verify_{today}.md"),
                "--json-out",
                str(REPORTS_DIR / f"llamafactory_training_env_verify_{today}.json"),
            ],
            180,
        ),
        (
            "llamafactory_training_cuda_readiness",
            [
                python,
                "scripts/assess_training_cuda_readiness.py",
                "--python",
                llamafactory_python,
                "--report-out",
                str(REPORTS_DIR / f"llamafactory_training_cuda_readiness_{today}.md"),
                "--json-out",
                str(REPORTS_DIR / f"llamafactory_training_cuda_readiness_{today}.json"),
            ],
            120,
        ),
        (
            "environment_manifest_consistency",
            [
                python,
                "scripts/check_environment_manifest_consistency.py",
                "--json-out",
                str(REPORTS_DIR / f"environment_manifest_consistency_{today}.json"),
                "--report-out",
                str(REPORTS_DIR / f"environment_manifest_consistency_{today}.md"),
            ],
            120,
        ),
        (
            "llamafactory_env_manifest_alignment",
            [
                python,
                "scripts/check_llamafactory_env_manifest_alignment.py",
                "--manifest",
                "environment-llamafactory-train.yml",
                "--python",
                llamafactory_python,
                "--json-out",
                str(REPORTS_DIR / f"llamafactory_env_manifest_alignment_{today}.json"),
                "--report-out",
                str(REPORTS_DIR / f"llamafactory_env_manifest_alignment_{today}.md"),
            ],
            120,
        ),
        (
            "llamafactory_historical_gpu_env_manifest_alignment",
            [
                python,
                "scripts/check_llamafactory_env_manifest_alignment.py",
                "--manifest",
                "environment-llamafactory-historical-gpu.yml",
                "--python",
                str(Path.home() / "anaconda3" / "envs" / "new_project" / "python.exe"),
                "--json-out",
                str(REPORTS_DIR / f"llamafactory_historical_gpu_env_manifest_alignment_{today}.json"),
                "--report-out",
                str(REPORTS_DIR / f"llamafactory_historical_gpu_env_manifest_alignment_{today}.md"),
            ],
            120,
        ),
        (
            "llamafactory_cuda_alignment_plan",
            [
                python,
                "scripts/build_llamafactory_cuda_alignment_plan.py",
                "--manifest",
                "environment-llamafactory-train.yml",
                "--python",
                llamafactory_python,
                "--alignment-report",
                str(REPORTS_DIR / f"llamafactory_env_manifest_alignment_{today}.json"),
                "--json-out",
                str(REPORTS_DIR / f"llamafactory_cuda_alignment_plan_{today}.json"),
                "--report-out",
                str(REPORTS_DIR / f"llamafactory_cuda_alignment_plan_{today}.md"),
            ],
            120,
        ),
        (
            "llamafactory_env_boundary_regression",
            [
                python,
                "scripts/check_llamafactory_env_boundary_regression.py",
                "--json-out",
                str(REPORTS_DIR / f"llamafactory_env_boundary_regression_{today}.json"),
                "--report-out",
                str(REPORTS_DIR / f"llamafactory_env_boundary_regression_{today}.md"),
            ],
            120,
        ),
        (
            "llamafactory_gpu_smoke_evidence",
            [
                python,
                "scripts/check_llamafactory_gpu_smoke_evidence.py",
                "--json-out",
                str(REPORTS_DIR / f"llamafactory_gpu_smoke_evidence_check_{today}.json"),
                "--report-out",
                str(REPORTS_DIR / f"llamafactory_gpu_smoke_evidence_check_{today}.md"),
            ],
            120,
        ),
        (
            "environment_reproducibility_claim_policy",
            [
                python,
                "scripts/check_environment_reproducibility_claim_policy.py",
                "--json-out",
                str(REPORTS_DIR / f"environment_reproducibility_claim_policy_{today}.json"),
                "--report-out",
                str(REPORTS_DIR / f"environment_reproducibility_claim_policy_{today}.md"),
            ],
            120,
        ),
        (
            "interview_demo_runner",
            [
                python,
                "scripts/run_interview_demo.py",
                "--report-out",
                str(REPORTS_DIR / f"interview_demo_runner_{today}.md"),
                "--json-out",
                str(REPORTS_DIR / f"interview_demo_runner_{today}.json"),
            ],
            300,
        ),
        (
            "langchain_local_model_gate",
            [
                python,
                "scripts/check_langchain_local_model_gate.py",
                "--json-out",
                str(REPORTS_DIR / f"langchain_local_model_gate_{today}.json"),
                "--report-out",
                str(REPORTS_DIR / f"langchain_local_model_gate_{today}.md"),
            ],
            120,
        ),
        (
            "manual_review_summary",
            [
                python,
                "-m",
                "src.eval.summarize_manual_review",
                "--input-csv",
                str(REPORTS_DIR / "manual_quality_review_pack_v1.csv"),
                "--report-out",
                str(REPORTS_DIR / "manual_quality_review_summary_v1.md"),
                "--json-out",
                str(REPORTS_DIR / "manual_quality_review_summary_v1.json"),
            ],
            120,
        ),
        (
            "manual_review_validation",
            [
                python,
                "-m",
                "src.eval.validate_manual_review",
                "--input-csv",
                str(REPORTS_DIR / "manual_quality_review_pack_v1.csv"),
                "--report-out",
                str(REPORTS_DIR / "manual_quality_review_validation_v1.md"),
                "--json-out",
                str(REPORTS_DIR / "manual_quality_review_validation_v1.json"),
                "--fail-on-invalid-shape",
            ],
            120,
        ),
        (
            "manual_review_pack_source_consistency",
            [
                python,
                "scripts/check_manual_review_pack_sources.py",
                "--input-csv",
                str(REPORTS_DIR / "manual_quality_review_pack_v1.csv"),
                "--json-out",
                str(REPORTS_DIR / "manual_quality_review_pack_source_consistency_v1.json"),
            ],
            120,
        ),
        (
            "manual_review_full48_provenance_check",
            [
                python,
                "scripts/check_manual_review_provenance.py",
                "--input-csv",
                str(REPORTS_DIR / "manual_quality_review_pack_v1.csv"),
                "--validation-json",
                str(REPORTS_DIR / "manual_quality_review_validation_v1.json"),
                "--summary-json",
                str(REPORTS_DIR / "manual_quality_review_summary_v1.json"),
                "--expected-provenance",
                "assistant_assisted_source_check_2026-05-08",
                "--json-out",
                str(REPORTS_DIR / "manual_quality_review_full48_provenance_check_v1.json"),
            ],
            120,
        ),
        (
            "manual_review_preservation_check",
            [
                python,
                "scripts/check_manual_review_preservation.py",
                "--json-out",
                str(REPORTS_DIR / "manual_quality_review_preservation_check_v1.json"),
            ],
            120,
        ),
        (
            "manual_review_sample10",
            [
                python,
                "-m",
                "src.eval.build_manual_review_subset",
                "--input-csv",
                str(REPORTS_DIR / "manual_quality_review_pack_v1.csv"),
                "--output-csv",
                str(REPORTS_DIR / "manual_quality_review_sample10_v1.csv"),
                "--report-out",
                str(REPORTS_DIR / "manual_quality_review_sample10_v1.md"),
                "--max-rows",
                "10",
            ],
            120,
        ),
        (
            "manual_review_sample10_cli_list",
            [
                python,
                "-m",
                "src.eval.manual_review_cli",
                "--input-csv",
                str(REPORTS_DIR / "manual_quality_review_sample10_v1.csv"),
                "--list",
            ],
            120,
        ),
        (
            "manual_review_sample10_summary",
            [
                python,
                "-m",
                "src.eval.summarize_manual_review",
                "--input-csv",
                str(REPORTS_DIR / "manual_quality_review_sample10_v1.csv"),
                "--report-out",
                str(REPORTS_DIR / "manual_quality_review_sample10_summary_v1.md"),
                "--json-out",
                str(REPORTS_DIR / "manual_quality_review_sample10_summary_v1.json"),
            ],
            120,
        ),
        (
            "manual_review_sample10_validation",
            [
                python,
                "-m",
                "src.eval.validate_manual_review",
                "--input-csv",
                str(REPORTS_DIR / "manual_quality_review_sample10_v1.csv"),
                "--report-out",
                str(REPORTS_DIR / "manual_quality_review_sample10_validation_v1.md"),
                "--json-out",
                str(REPORTS_DIR / "manual_quality_review_sample10_validation_v1.json"),
            ],
            120,
        ),
        (
            "manual_review_sample10_provenance_check",
            [
                python,
                "scripts/check_manual_review_provenance.py",
                "--input-csv",
                str(REPORTS_DIR / "manual_quality_review_sample10_v1.csv"),
                "--validation-json",
                str(REPORTS_DIR / "manual_quality_review_sample10_validation_v1.json"),
                "--summary-json",
                str(REPORTS_DIR / "manual_quality_review_sample10_summary_v1.json"),
                "--expected-provenance",
                "assistant_assisted_source_check_2026-05-08",
                "--json-out",
                str(REPORTS_DIR / "manual_quality_review_sample10_provenance_check_v1.json"),
            ],
            120,
        ),
        (
            "manual_review_sample10_subset_consistency",
            [
                python,
                "scripts/check_manual_review_subset_consistency.py",
                "--full-csv",
                str(REPORTS_DIR / "manual_quality_review_pack_v1.csv"),
                "--subset-csv",
                str(REPORTS_DIR / "manual_quality_review_sample10_v1.csv"),
                "--json-out",
                str(REPORTS_DIR / "manual_quality_review_sample10_subset_consistency_v1.json"),
            ],
            120,
        ),
        (
            "manual_review_sample10_form",
            [
                python,
                "-m",
                "src.eval.build_manual_review_form",
                "--input-csv",
                str(REPORTS_DIR / "manual_quality_review_sample10_v1.csv"),
                "--report-out",
                str(REPORTS_DIR / "manual_quality_review_sample10_form_v1.md"),
            ],
            120,
        ),
        (
            "project_claim_gates",
            [
                python,
                "scripts/check_project_claim_gates.py",
                "--reports-dir",
                str(REPORTS_DIR),
                "--json-out",
                str(REPORTS_DIR / f"project_claim_gates_{today}.json"),
            ],
            120,
        ),
        (
            "document_claim_staleness",
            [
                python,
                "scripts/check_document_claim_staleness.py",
                "--json-out",
                str(REPORTS_DIR / f"document_claim_staleness_{today}.json"),
                "--report-out",
                str(REPORTS_DIR / f"document_claim_staleness_{today}.md"),
            ],
            120,
        ),
        (
            "goal_completion_audit",
            [
                python,
                "scripts/build_goal_completion_audit.py",
                "--json-out",
                str(REPORTS_DIR / f"goal_completion_audit_{today}.json"),
                "--report-out",
                str(REPORTS_DIR / f"goal_completion_audit_{today}.md"),
            ],
            120,
        ),
        (
            "goal_gap_classification",
            [
                python,
                "scripts/check_goal_gap_classification.py",
                "--audit",
                str(REPORTS_DIR / f"goal_completion_audit_{today}.json"),
                "--json-out",
                str(REPORTS_DIR / f"goal_gap_classification_{today}.json"),
                "--report-out",
                str(REPORTS_DIR / f"goal_gap_classification_{today}.md"),
            ],
            120,
        ),
        (
            "project_artifact_manifest",
            [
                python,
                "scripts/build_project_artifact_manifest.py",
                "--root",
                str(REPO_ROOT),
                "--json-out",
                str(REPORTS_DIR / f"project_artifact_manifest_{today}.json"),
            ],
            120,
        ),
        (
            "project_artifact_manifest_check",
            [
                python,
                "scripts/check_project_artifact_manifest.py",
                "--manifest",
                str(REPORTS_DIR / f"project_artifact_manifest_{today}.json"),
                "--json-out",
                str(REPORTS_DIR / f"project_artifact_manifest_check_{today}.json"),
            ],
            120,
        ),
    ]


def _heavy_boundaries() -> list[dict[str, str]]:
    return [
        {
            "item": "LlamaFactory dedicated clean-room CUDA reproduction",
            "status": "not_run_heavy_boundary",
            "reason": "Historical GPU smoke passed, but dedicated llamafactory-train is checked separately and still must show CUDA torch plus a smallest SFT smoke before claiming clean-room CUDA reproduction.",
            "evidence_boundary": "reports/llamafactory_gpu_smoke_2026-05-06.md proves historical GPU smoke, not clean-room CUDA reproduction.",
        },
        {
            "item": "Fresh conda environment creation on another machine",
            "status": "not_run_heavy_boundary",
            "reason": "Current clean-room evidence is workspace venv based and machine-specific.",
            "evidence_boundary": "CUDA wheels, drivers, hardware, and mirrors remain cross-machine variables.",
        },
    ]


def _load_json(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return {"error": "invalid_json"}


def _collect_summary() -> dict[str, Any]:
    today = date.today().isoformat()
    latest_gpu_smoke_json = _latest_gpu_smoke_report()
    manual = _load_json(REPORTS_DIR / "manual_quality_review_summary_v1.json")
    manual_validation = _load_json(REPORTS_DIR / "manual_quality_review_validation_v1.json")
    manual_pack_sources = _load_json(REPORTS_DIR / "manual_quality_review_pack_source_consistency_v1.json")
    manual_full_provenance = _load_json(REPORTS_DIR / "manual_quality_review_full48_provenance_check_v1.json")
    manual_review_preservation = _load_json(REPORTS_DIR / "manual_quality_review_preservation_check_v1.json")
    manual_sample10 = _load_json(REPORTS_DIR / "manual_quality_review_sample10_summary_v1.json")
    manual_sample10_validation = _load_json(REPORTS_DIR / "manual_quality_review_sample10_validation_v1.json")
    manual_sample10_provenance = _load_json(REPORTS_DIR / "manual_quality_review_sample10_provenance_check_v1.json")
    manual_sample10_subset = _load_json(REPORTS_DIR / "manual_quality_review_sample10_subset_consistency_v1.json")
    project_claim_gates = _load_json(REPORTS_DIR / f"project_claim_gates_{today}.json")
    document_claim_staleness = _load_json(REPORTS_DIR / f"document_claim_staleness_{today}.json")
    goal_completion_audit = _load_json(REPORTS_DIR / f"goal_completion_audit_{today}.json")
    goal_gap_classification = _load_json(REPORTS_DIR / f"goal_gap_classification_{today}.json")
    project_artifact_manifest = _load_json(REPORTS_DIR / f"project_artifact_manifest_{today}.json")
    project_artifact_manifest_check = _load_json(REPORTS_DIR / f"project_artifact_manifest_check_{today}.json")
    manual_sample10_form = REPORTS_DIR / "manual_quality_review_sample10_form_v1.md"
    demo = _load_json(REPORTS_DIR / f"interview_demo_runner_{today}.json")
    full_ml = _load_json(REPORTS_DIR / f"project_verification_full_ml_preflight_{today}.json")
    llamafactory = _load_json(REPORTS_DIR / f"llamafactory_cleanroom_preflight_{today}.json")
    training_env = _load_json(REPORTS_DIR / f"llamafactory_training_env_options_{today}.json")
    training_manifest = _load_json(REPORTS_DIR / f"llamafactory_training_env_manifest_check_{today}.json")
    training_env_verify = _load_json(REPORTS_DIR / f"llamafactory_training_env_verify_{today}.json")
    training_cuda = _load_json(REPORTS_DIR / f"llamafactory_training_cuda_readiness_{today}.json")
    gpu_smoke_evidence = _load_json(REPORTS_DIR / f"llamafactory_gpu_smoke_evidence_check_{today}.json")
    env_manifest_alignment = _load_json(REPORTS_DIR / f"llamafactory_env_manifest_alignment_{today}.json")
    historical_gpu_env_alignment = _load_json(
        REPORTS_DIR / f"llamafactory_historical_gpu_env_manifest_alignment_{today}.json"
    )
    cuda_alignment_plan = _load_json(REPORTS_DIR / f"llamafactory_cuda_alignment_plan_{today}.json")
    cuda_alignment_attempt = _load_json(REPORTS_DIR / f"llamafactory_cuda_alignment_attempt_{today}.json")
    env_boundary_regression = _load_json(REPORTS_DIR / f"llamafactory_env_boundary_regression_{today}.json")
    environment_manifest = _load_json(REPORTS_DIR / f"environment_manifest_consistency_{today}.json")
    env_repro_claim_policy = _load_json(REPORTS_DIR / f"environment_reproducibility_claim_policy_{today}.json")
    langchain_local_model = _load_json(REPORTS_DIR / f"langchain_local_model_gate_{today}.json")
    gpu_smoke = _load_json(latest_gpu_smoke_json) if latest_gpu_smoke_json else {}
    return {
        "manual_review_status": manual.get("status"),
        "manual_review_fully_scored_rows": manual.get("fully_scored_rows"),
        "manual_review_validation_status": manual_validation.get("status"),
        "manual_review_validation_rows_with_provenance": manual_validation.get("rows_with_provenance"),
        "manual_review_pack_source_consistency_status": manual_pack_sources.get("status"),
        "manual_review_pack_source_consistency_mismatch_count": manual_pack_sources.get("mismatch_count"),
        "manual_review_full48_provenance_check_status": manual_full_provenance.get("status"),
        "manual_review_full48_reviewed_rows": manual_full_provenance.get("reviewed_rows"),
        "manual_review_preservation_check_status": manual_review_preservation.get("status"),
        "manual_review_sample10_status": manual_sample10.get("status"),
        "manual_review_sample10_fully_scored_rows": manual_sample10.get("fully_scored_rows"),
        "manual_review_sample10_validation_status": manual_sample10_validation.get("status"),
        "manual_review_sample10_validation_fully_valid_rows": manual_sample10_validation.get("fully_valid_rows"),
        "manual_review_sample10_validation_rows_with_provenance": manual_sample10_validation.get("rows_with_provenance"),
        "manual_review_sample10_provenance_check_status": manual_sample10_provenance.get("status"),
        "manual_review_sample10_provenance": manual_sample10_provenance.get("expected_provenance"),
        "manual_review_sample10_subset_consistency_status": manual_sample10_subset.get("status"),
        "manual_review_sample10_subset_consistency_mismatch_count": manual_sample10_subset.get("mismatch_count"),
        "manual_review_sample10_form_exists": manual_sample10_form.exists(),
        "project_claim_gates_status": project_claim_gates.get("status"),
        "document_claim_staleness_status": document_claim_staleness.get("status"),
        "document_claim_staleness_findings": document_claim_staleness.get("finding_count"),
        "goal_completion_audit_status": goal_completion_audit.get("overall_status"),
        "goal_completion_audit_open_gaps": len(goal_completion_audit.get("open_gaps", [])),
        "goal_gap_classification_status": goal_gap_classification.get("status"),
        "remaining_work_class": goal_gap_classification.get("remaining_work_class"),
        "project_artifact_manifest_file_count": project_artifact_manifest.get("file_count"),
        "project_artifact_manifest_check_status": project_artifact_manifest_check.get("status"),
        "interview_demo_status": demo.get("overall_status"),
        "full_ml_preflight_status": full_ml.get("status"),
        "llamafactory_readiness": llamafactory.get("readiness"),
        "llamafactory_end_to_end_training_status": llamafactory.get("end_to_end_training_status"),
        "llamafactory_training_env_recommendation": training_env.get("recommendation"),
        "llamafactory_training_env_manifest_status": training_manifest.get("status"),
        "llamafactory_training_env_verify_status": training_env_verify.get("status"),
        "llamafactory_training_env_python": training_env_verify.get("python"),
        "llamafactory_training_env_torch_cuda_available": training_env_verify.get("import_probe", {}).get("torch_cuda_available"),
        "llamafactory_training_env_boundary": training_env_verify.get("training_boundary"),
        "llamafactory_training_cuda_readiness_status": training_cuda.get("status"),
        "llamafactory_training_cuda_recommendation": training_cuda.get("recommendation"),
        "llamafactory_gpu_smoke_evidence_status": gpu_smoke_evidence.get("status"),
        "llamafactory_env_manifest_alignment_status": env_manifest_alignment.get("status"),
        "llamafactory_env_manifest_alignment": env_manifest_alignment.get("alignment_status"),
        "llamafactory_historical_gpu_env_manifest_alignment_status": historical_gpu_env_alignment.get("status"),
        "llamafactory_historical_gpu_env_manifest_alignment": historical_gpu_env_alignment.get("alignment_status"),
        "llamafactory_cuda_alignment_plan_status": cuda_alignment_plan.get("status"),
        "llamafactory_cuda_alignment_attempt_status": cuda_alignment_attempt.get("status"),
        "llamafactory_env_boundary_regression_status": env_boundary_regression.get("status"),
        "environment_manifest_consistency_status": environment_manifest.get("status"),
        "environment_manifest_boundary_separated": environment_manifest.get("checks", {}).get("boundary_separated"),
        "environment_reproducibility_claim_policy_status": env_repro_claim_policy.get("status"),
        "environment_reproducibility_level": env_repro_claim_policy.get("reproducibility_level"),
        "langchain_local_model_gate_status": langchain_local_model.get("status"),
        "langchain_local_model_quality_case_count": langchain_local_model.get("quality_bundle", {}).get("case_count"),
        "langchain_local_model_warning_count": len(langchain_local_model.get("warnings", [])),
        "llamafactory_gpu_smoke_report": _relative_to_repo(latest_gpu_smoke_json) if latest_gpu_smoke_json else None,
        "llamafactory_gpu_smoke_status": gpu_smoke.get("status"),
        "llamafactory_gpu_smoke_sft_status": gpu_smoke.get("sft", {}).get("status"),
        "llamafactory_gpu_smoke_dpo_status": gpu_smoke.get("dpo", {}).get("status"),
    }


def _write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def _write_markdown(path: Path, payload: dict[str, Any]) -> None:
    lines = [
        "# Project Verification Runner Report",
        "",
        f"Generated date: {payload['generated_date']}",
        f"Python: `{payload['python']}`",
        f"Overall status: `{payload['overall_status']}`",
        "",
        "## Purpose",
        "",
        "This report runs the non-heavy verification control plane for the interview project. It verifies source compilation, full-ML environment preflight, LlamaFactory training-readiness preflight, training-environment option assessment, training-environment manifest shape, LlamaFactory smoke-script syntax, selected LlamaFactory training-env imports, training CUDA readiness, environment manifest consistency, dedicated LlamaFactory env-manifest alignment, historical GPU env-manifest alignment, dedicated CUDA alignment plan, LlamaFactory environment-boundary regression, interview demo smoke, LangChain local-model evidence, manual-review pack summary, manual-review sample10 generation, sample10 validation, goal gap classification, and sample10 review-form generation.",
        "",
        "It does not run LlamaFactory end-to-end training or prove cross-machine CUDA reproducibility.",
        "",
        "## Summary",
        "",
        "| Item | Value |",
        "| --- | --- |",
    ]
    for key, value in payload["summary"].items():
        lines.append(f"| `{key}` | `{value}` |")

    lines.extend(["", "## Artifact Checks", "", "| Artifact | Exists | Type |", "| --- | --- | --- |"])
    for item in payload["artifact_checks"]:
        lines.append(f"| `{item['path']}` | `{item['exists']}` | `{item['type']}` |")

    lines.extend(["", "## Command Steps", ""])
    for step in payload["steps"]:
        lines.extend(
            [
                f"### {step['name']}",
                "",
                f"- Status: `{'passed' if step['returncode'] == 0 else 'failed'}`",
                f"- Return code: `{step['returncode']}`",
                f"- Elapsed seconds: `{step['elapsed_seconds']:.2f}`",
                "",
                "Command:",
                "",
                "```powershell",
                _format_command(step["command"]),
                "```",
                "",
                "Stdout:",
                "",
                "```text",
                _shorten(step["stdout"]),
                "```",
            ]
        )
        if step["stderr"]:
            lines.extend(["", "Stderr:", "", "```text", _shorten(step["stderr"]), "```"])
        lines.append("")

    lines.extend(["## Heavy Boundaries", "", "| Item | Status | Reason |", "| --- | --- | --- |"])
    for item in payload["heavy_boundaries"]:
        lines.append(f"| `{item['item']}` | `{item['status']}` | {item['reason']} |")

    lines.extend(
        [
            "",
            "## Claim Boundary",
            "",
            "Can claim:",
            "",
            "- A project-level non-heavy verification runner exists and completed successfully.",
            "- The runner checks compile, full-ML preflight, interview demo, and manual-review summary paths.",
            "- Runtime, full-ML, dedicated training manifest, and historical GPU training-env claims are checked as separate environment tracks.",
            "- LangChain local-model evidence is checked with a path-smoke versus quality-eval boundary.",
            "",
            "Cannot claim from this runner:",
            "",
            "- Independent human expert review labels.",
        "- LlamaFactory dedicated clean-room CUDA reproduction.",
            "- Production-grade deployment or cross-machine CUDA reproducibility.",
        ]
    )
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    today = date.today().isoformat()
    parser.add_argument("--python", default=sys.executable)
    parser.add_argument(
        "--llamafactory-python",
        default=str(Path.home() / "anaconda3" / "envs" / "llamafactory-train" / "python.exe"),
        help="Dedicated LlamaFactory training environment to verify separately from the runner Python.",
    )
    parser.add_argument(
        "--report-out",
        default=str(REPORTS_DIR / f"project_verification_runner_{today}.md"),
    )
    parser.add_argument(
        "--json-out",
        default=str(REPORTS_DIR / f"project_verification_runner_{today}.json"),
    )
    return parser.parse_args()


def main() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    args = parse_args()

    steps: list[CommandStep] = []
    for name, command, timeout in _build_steps(args):
        print(f"running {name}...")
        steps.append(_run_command(name, command, timeout))

    artifact_checks = _artifact_checks()
    summary = _collect_summary()
    all_artifacts_exist = all(item["exists"] for item in artifact_checks)
    all_steps_passed = all(step.passed for step in steps)
    overall_status = "passed" if all_artifacts_exist and all_steps_passed else "failed"
    payload: dict[str, Any] = {
        "generated_date": date.today().isoformat(),
        "python": args.python,
        "overall_status": overall_status,
        "artifact_checks": artifact_checks,
        "steps": [asdict(step) for step in steps],
        "summary": summary,
        "heavy_boundaries": _heavy_boundaries(),
    }
    _write_json(Path(args.json_out), payload)
    _write_markdown(Path(args.report_out), payload)

    print(f"overall_status: {overall_status}")
    print(f"wrote markdown report to {args.report_out}")
    print(f"wrote json report to {args.json_out}")
    raise SystemExit(0 if overall_status == "passed" else 1)


if __name__ == "__main__":
    main()
