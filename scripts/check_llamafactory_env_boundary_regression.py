"""Regression check for LlamaFactory environment claim boundaries.

This guards against a subtle but high-impact evidence bug: using the historical
GPU environment as if it proved the dedicated `llamafactory-train` clean-room
environment. The check is intentionally small and evidence-file based so it can
run inside the non-heavy verifier.
"""

from __future__ import annotations

import argparse
import json
from datetime import date
from pathlib import Path
from typing import Any


DEDICATED_MARKER = "envs\\llamafactory-train\\python.exe"
HISTORICAL_GPU_MARKER = "envs\\new_project\\python.exe"


def _read_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def _norm(path: str) -> str:
    return path.replace("/", "\\").lower()


def _contains_text(values: list[str], needle: str) -> bool:
    return any(needle in value for value in values)


def check(
    *,
    training_env_verify: Path,
    training_cuda_readiness: Path,
    environment_manifest_consistency: Path,
) -> dict[str, Any]:
    env_report = _read_json(training_env_verify)
    cuda_report = _read_json(training_cuda_readiness)
    manifest_report = _read_json(environment_manifest_consistency)

    env_python = _norm(str(env_report.get("python", "")))
    cuda_python = _norm(str(cuda_report.get("python", "")))
    manifest_checks = manifest_report.get("checks", {})
    manifest_python = _norm(str(manifest_checks.get("dedicated_training_python", "")))
    cannot_claim = [str(item) for item in manifest_report.get("claim_boundary", {}).get("cannot_claim", [])]

    env_cuda_available = env_report.get("import_probe", {}).get("torch_cuda_available")
    cuda_probe_available = cuda_report.get("torch", {}).get("torch_cuda_available")
    cuda_status = cuda_report.get("status")
    env_boundary = env_report.get("training_boundary")

    errors: list[str] = []
    warnings: list[str] = []

    for label, value in [
        ("training env verify python", env_python),
        ("CUDA readiness python", cuda_python),
        ("environment manifest dedicated python", manifest_python),
    ]:
        if DEDICATED_MARKER not in value:
            errors.append(f"{label} is not dedicated llamafactory-train: {value}")
        if HISTORICAL_GPU_MARKER in value:
            errors.append(f"{label} points at historical GPU env: {value}")

    if env_python != cuda_python:
        errors.append(f"env verify python and CUDA readiness python differ: {env_python!r} vs {cuda_python!r}")
    if env_python != manifest_python:
        errors.append(f"env verify python and manifest dedicated python differ: {env_python!r} vs {manifest_python!r}")

    if env_report.get("status") != "PASS":
        errors.append(f"training env verify status is not PASS: {env_report.get('status')!r}")
    if manifest_report.get("status") != "PASS":
        errors.append(f"environment manifest consistency is not PASS: {manifest_report.get('status')!r}")
    if manifest_checks.get("boundary_separated") is not True:
        errors.append("environment manifest did not mark boundary_separated=True")
    if env_cuda_available != cuda_probe_available:
        errors.append(
            "torch CUDA availability differs between env verify and CUDA readiness: "
            f"{env_cuda_available!r} vs {cuda_probe_available!r}"
        )

    if env_cuda_available is True:
        if cuda_status != "cuda_ready_for_smoke":
            errors.append(f"CUDA-ready env has unexpected readiness status: {cuda_status!r}")
        if env_boundary != "cuda_available_not_training_run":
            errors.append(f"CUDA-ready env has unexpected training boundary: {env_boundary!r}")
        warnings.append("Dedicated env is CUDA-visible, but this still does not prove SFT/DPO smoke ran there.")
    else:
        if cuda_status == "cuda_ready_for_smoke":
            errors.append("CPU-only dedicated env was incorrectly marked cuda_ready_for_smoke")
        if env_boundary != "cpu_torch_import_only_training_smoke_not_verified":
            errors.append(f"CPU-only env has unexpected training boundary: {env_boundary!r}")
        if not _contains_text(cannot_claim, "dedicated llamafactory-train clean-room CUDA reproduction is complete"):
            errors.append("cannot_claim is missing dedicated clean-room CUDA boundary")
        if not _contains_text(cannot_claim, "historical new_project GPU smoke evidence proves dedicated"):
            errors.append("cannot_claim is missing historical-vs-dedicated boundary")
        warnings.append("Dedicated env is import-clean but CPU-only; keep historical GPU evidence separate.")

    return {
        "generated_date": date.today().isoformat(),
        "inputs": {
            "training_env_verify": str(training_env_verify),
            "training_cuda_readiness": str(training_cuda_readiness),
            "environment_manifest_consistency": str(environment_manifest_consistency),
        },
        "checks": {
            "training_env_verify_python": env_report.get("python"),
            "training_cuda_readiness_python": cuda_report.get("python"),
            "manifest_dedicated_training_python": manifest_checks.get("dedicated_training_python"),
            "env_torch_version": env_report.get("import_probe", {}).get("torch_version"),
            "env_cuda_available": env_cuda_available,
            "cuda_readiness_status": cuda_status,
            "environment_manifest_status": manifest_report.get("status"),
            "boundary_separated": manifest_checks.get("boundary_separated"),
        },
        "errors": errors,
        "warnings": warnings,
        "status": "PASS" if not errors else "FAIL",
        "claim_boundary": {
            "can_claim": [
                "Dedicated llamafactory-train reports are checked independently from historical GPU smoke evidence.",
                "Historical GPU smoke evidence remains valid only for the historical GPU environment.",
            ],
            "cannot_claim": [
                "Historical GPU smoke evidence proves dedicated llamafactory-train CUDA readiness.",
                "Dedicated clean-room CUDA SFT/DPO reproduction is complete unless a dedicated CUDA smoke exists.",
            ],
        },
    }


def _write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def _write_markdown(path: Path, payload: dict[str, Any]) -> None:
    lines = [
        "# LlamaFactory Environment Boundary Regression Check",
        "",
        f"Generated date: {payload['generated_date']}",
        f"Status: `{payload['status']}`",
        "",
        "## Checks",
        "",
        "| Check | Value |",
        "| --- | --- |",
    ]
    for key, value in payload["checks"].items():
        lines.append(f"| `{key}` | `{value}` |")

    lines.extend(["", "## Errors", ""])
    lines.extend(f"- {error}" for error in payload["errors"]) if payload["errors"] else lines.append("- None")

    lines.extend(["", "## Warnings", ""])
    lines.extend(f"- {warning}" for warning in payload["warnings"]) if payload["warnings"] else lines.append("- None")

    lines.extend(["", "## Claim Boundary", "", "Can claim:", ""])
    lines.extend(f"- {item}" for item in payload["claim_boundary"]["can_claim"])
    lines.extend(["", "Cannot claim:", ""])
    lines.extend(f"- {item}" for item in payload["claim_boundary"]["cannot_claim"])

    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    today = date.today().isoformat()
    parser.add_argument(
        "--training-env-verify",
        default=f"reports/llamafactory_training_env_verify_{today}.json",
    )
    parser.add_argument(
        "--training-cuda-readiness",
        default=f"reports/llamafactory_training_cuda_readiness_{today}.json",
    )
    parser.add_argument(
        "--environment-manifest-consistency",
        default=f"reports/environment_manifest_consistency_{today}.json",
    )
    parser.add_argument(
        "--json-out",
        default=f"reports/llamafactory_env_boundary_regression_{today}.json",
    )
    parser.add_argument(
        "--report-out",
        default=f"reports/llamafactory_env_boundary_regression_{today}.md",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    payload = check(
        training_env_verify=Path(args.training_env_verify),
        training_cuda_readiness=Path(args.training_cuda_readiness),
        environment_manifest_consistency=Path(args.environment_manifest_consistency),
    )
    _write_json(Path(args.json_out), payload)
    _write_markdown(Path(args.report_out), payload)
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
