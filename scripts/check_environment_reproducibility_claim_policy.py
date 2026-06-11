"""Check environment reproducibility claims are safe and non-conflated.

This gate answers a different question from "is every environment fully
reproduced?". It answers: "Can we safely explain the current environment story
in an interview without overstating dedicated CUDA reproduction?"
"""

from __future__ import annotations

import argparse
import json
from datetime import date
from pathlib import Path
from typing import Any


REPO_ROOT = Path(__file__).resolve().parents[1]


def _read_json(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


def _expect(errors: list[str], label: str, actual: Any, expected: Any) -> None:
    if actual != expected:
        errors.append(f"{label}: expected {expected!r}, got {actual!r}")


def check(
    *,
    full_ml_preflight: Path,
    environment_manifest: Path,
    dedicated_alignment: Path,
    historical_alignment: Path,
    cuda_attempt: Path,
    gpu_smoke_evidence: Path,
) -> dict[str, Any]:
    full_ml = _read_json(full_ml_preflight)
    env_manifest = _read_json(environment_manifest)
    dedicated = _read_json(dedicated_alignment)
    historical = _read_json(historical_alignment)
    attempt = _read_json(cuda_attempt)
    gpu_smoke = _read_json(gpu_smoke_evidence)

    errors: list[str] = []
    warnings: list[str] = []

    _expect(errors, "full ML preflight", full_ml.get("status"), "PASS")
    _expect(errors, "environment manifest consistency", env_manifest.get("status"), "PASS")
    _expect(errors, "environment manifest boundary separation", env_manifest.get("checks", {}).get("boundary_separated"), True)
    _expect(errors, "dedicated env alignment report", dedicated.get("status"), "PASS")
    _expect(errors, "historical GPU env alignment report", historical.get("status"), "PASS")
    _expect(errors, "historical GPU env alignment", historical.get("alignment_status"), "aligned_cuda_target")
    _expect(errors, "historical GPU torch CUDA available", historical.get("torch_runtime", {}).get("cuda_available"), True)
    _expect(errors, "GPU smoke evidence", gpu_smoke.get("status"), "PASS")

    dedicated_alignment_status = dedicated.get("alignment_status")
    attempt_status = attempt.get("status")
    if dedicated_alignment_status == "aligned_cuda_target":
        if dedicated.get("torch_runtime", {}).get("cuda_available") is not True:
            errors.append("dedicated env claims aligned_cuda_target but torch CUDA is not available")
        reproducibility_level = "dedicated_cuda_ready"
    elif dedicated_alignment_status == "known_cuda_torch_mismatch":
        if attempt_status not in {"TIMEOUT_NO_ALIGNMENT", "FAILED_NO_ALIGNMENT"}:
            errors.append(
                "dedicated env has known CUDA mismatch but no recorded failed/timeout alignment attempt"
            )
        if dedicated.get("torch_runtime", {}).get("cuda_available") is True:
            errors.append("dedicated env mismatch report conflicts with torch CUDA availability")
        reproducibility_level = "claim_safe_with_dedicated_cuda_boundary"
        warnings.append(
            "Dedicated clean-room CUDA is not complete; use historical GPU smoke evidence for training claims."
        )
    else:
        errors.append(f"unexpected dedicated alignment status: {dedicated_alignment_status!r}")
        reproducibility_level = "unsafe"

    can_claim = [
        "Runtime, full-ML, dedicated training, and historical GPU environment tracks are separated.",
        "Historical GPU environment is aligned with its CUDA manifest and supports the recorded SFT/DPO smoke evidence.",
        "Dedicated llamafactory-train CUDA mismatch is explicitly detected and bounded.",
    ]
    cannot_claim = [
        "Dedicated llamafactory-train clean-room CUDA reproduction is complete.",
        "Cross-machine CUDA reproduction is proven.",
        "Historical GPU smoke evidence proves the dedicated env is CUDA-ready.",
    ]
    if reproducibility_level == "dedicated_cuda_ready":
        can_claim.append("Dedicated llamafactory-train CUDA packages are aligned.")
        cannot_claim = [item for item in cannot_claim if not item.startswith("Dedicated llamafactory-train")]

    return {
        "generated_date": date.today().isoformat(),
        "status": "PASS" if not errors else "FAIL",
        "reproducibility_level": reproducibility_level,
        "inputs": {
            "full_ml_preflight": str(full_ml_preflight),
            "environment_manifest": str(environment_manifest),
            "dedicated_alignment": str(dedicated_alignment),
            "historical_alignment": str(historical_alignment),
            "cuda_attempt": str(cuda_attempt),
            "gpu_smoke_evidence": str(gpu_smoke_evidence),
        },
        "checks": {
            "full_ml_preflight_status": full_ml.get("status"),
            "environment_manifest_status": env_manifest.get("status"),
            "boundary_separated": env_manifest.get("checks", {}).get("boundary_separated"),
            "dedicated_alignment_status": dedicated_alignment_status,
            "dedicated_cuda_available": dedicated.get("torch_runtime", {}).get("cuda_available"),
            "cuda_alignment_attempt_status": attempt_status,
            "historical_alignment_status": historical.get("alignment_status"),
            "historical_cuda_available": historical.get("torch_runtime", {}).get("cuda_available"),
            "gpu_smoke_evidence_status": gpu_smoke.get("status"),
        },
        "errors": errors,
        "warnings": warnings,
        "claim_boundary": {
            "can_claim": can_claim,
            "cannot_claim": cannot_claim,
        },
    }


def _write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def _write_markdown(path: Path, payload: dict[str, Any]) -> None:
    lines = [
        "# Environment Reproducibility Claim Policy",
        "",
        f"Generated date: {payload['generated_date']}",
        f"Status: `{payload['status']}`",
        f"Reproducibility level: `{payload['reproducibility_level']}`",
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
    parser.add_argument("--full-ml-preflight", default=f"reports/project_verification_full_ml_preflight_{today}.json")
    parser.add_argument("--environment-manifest", default=f"reports/environment_manifest_consistency_{today}.json")
    parser.add_argument("--dedicated-alignment", default=f"reports/llamafactory_env_manifest_alignment_{today}.json")
    parser.add_argument(
        "--historical-alignment",
        default=f"reports/llamafactory_historical_gpu_env_manifest_alignment_{today}.json",
    )
    parser.add_argument("--cuda-attempt", default=f"reports/llamafactory_cuda_alignment_attempt_{today}.json")
    parser.add_argument("--gpu-smoke-evidence", default=f"reports/llamafactory_gpu_smoke_evidence_check_{today}.json")
    parser.add_argument("--json-out", default=f"reports/environment_reproducibility_claim_policy_{today}.json")
    parser.add_argument("--report-out", default=f"reports/environment_reproducibility_claim_policy_{today}.md")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    payload = check(
        full_ml_preflight=Path(args.full_ml_preflight),
        environment_manifest=Path(args.environment_manifest),
        dedicated_alignment=Path(args.dedicated_alignment),
        historical_alignment=Path(args.historical_alignment),
        cuda_attempt=Path(args.cuda_attempt),
        gpu_smoke_evidence=Path(args.gpu_smoke_evidence),
    )
    _write_json(Path(args.json_out), payload)
    _write_markdown(Path(args.report_out), payload)
    print(f"status: {payload['status']}")
    print(f"reproducibility_level: {payload['reproducibility_level']}")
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
