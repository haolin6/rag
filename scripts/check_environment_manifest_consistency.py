"""Check that environment manifests and environment reports are not conflated.

The project has three separate environment claims:

1. `requirements-runtime.txt` is the small routed-agent demo runtime.
2. `requirements.txt` is the full ML workspace manifest.
3. `environment-llamafactory-train.yml` is the dedicated training env manifest.
   Historical GPU smoke evidence can still use `new_project`, but it must not
   be conflated with dedicated clean-room CUDA reproduction.

This script verifies those boundaries from files and generated reports.
"""

from __future__ import annotations

import argparse
import json
from datetime import date
from pathlib import Path
from typing import Any

import yaml


FULL_ML_REQUIRED = {
    "torch",
    "transformers",
    "peft",
    "accelerate",
    "trl",
    "sentence-transformers",
    "scikit-learn",
    "numpy",
    "pandas",
    "PyYAML",
    "datasets",
    "huggingface-hub",
    "langchain",
    "langchain-core",
}
RUNTIME_REQUIRED = {
    "numpy",
    "scipy",
    "scikit-learn",
    "PyYAML",
    "langchain",
    "langchain-core",
}
RUNTIME_FORBIDDEN_HEAVY = {
    "torch",
    "transformers",
    "peft",
    "accelerate",
    "trl",
    "datasets",
    "sentence-transformers",
    "huggingface-hub",
    "safetensors",
    "tokenizers",
}


def _read_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def _parse_requirements(path: Path) -> dict[str, str]:
    pins: dict[str, str] = {}
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or line.startswith("--"):
            continue
        if "==" not in line:
            continue
        name, version = line.split("==", 1)
        pins[name.strip()] = version.strip()
    return pins


def _load_yaml(path: Path) -> dict[str, Any]:
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    return data if isinstance(data, dict) else {}


def _pip_entries(manifest: dict[str, Any]) -> list[str]:
    entries: list[str] = []
    dependencies = manifest.get("dependencies", [])
    if not isinstance(dependencies, list):
        return entries
    for dependency in dependencies:
        if isinstance(dependency, dict) and isinstance(dependency.get("pip"), list):
            entries.extend(str(item) for item in dependency["pip"])
    return entries


def _dependency_strings(manifest: dict[str, Any]) -> list[str]:
    dependencies = manifest.get("dependencies", [])
    if not isinstance(dependencies, list):
        return []
    return [str(item) for item in dependencies if not isinstance(item, dict)]


def _normalise_path_text(path: str) -> str:
    return path.replace("/", "\\").lower()


def check(
    *,
    requirements: Path,
    runtime_requirements: Path,
    training_manifest: Path,
    full_ml_preflight: Path,
    training_env_verify: Path,
    training_cuda_readiness: Path,
    training_manifest_check: Path,
) -> dict[str, Any]:
    full_pins = _parse_requirements(requirements)
    runtime_pins = _parse_requirements(runtime_requirements)
    training_manifest_data = _load_yaml(training_manifest)
    full_ml_report = _read_json(full_ml_preflight)
    training_env_report = _read_json(training_env_verify)
    cuda_report = _read_json(training_cuda_readiness)
    manifest_check = _read_json(training_manifest_check)

    errors: list[str] = []
    warnings: list[str] = []

    missing_full = sorted(FULL_ML_REQUIRED - set(full_pins))
    if missing_full:
        errors.append(f"requirements.txt missing full-ML pins: {missing_full}")

    missing_runtime = sorted(RUNTIME_REQUIRED - set(runtime_pins))
    if missing_runtime:
        errors.append(f"requirements-runtime.txt missing runtime pins: {missing_runtime}")

    runtime_heavy = sorted(RUNTIME_FORBIDDEN_HEAVY & set(runtime_pins))
    if runtime_heavy:
        errors.append(f"requirements-runtime.txt includes heavy packages: {runtime_heavy}")

    if full_ml_report.get("status") != "PASS":
        errors.append(f"full ML preflight status is not PASS: {full_ml_report.get('status')!r}")

    report_packages = {
        str(row.get("package")): row
        for row in full_ml_report.get("packages", [])
        if isinstance(row, dict) and row.get("package")
    }
    for package, expected_version in full_pins.items():
        row = report_packages.get(package)
        if row is None:
            errors.append(f"full ML preflight missing package row: {package}")
            continue
        if row.get("expected") != expected_version:
            errors.append(
                f"full ML preflight expected version mismatch for {package}: "
                f"{row.get('expected')!r} vs {expected_version!r}"
            )
        if row.get("installed") != expected_version:
            errors.append(
                f"full ML preflight installed version mismatch for {package}: "
                f"{row.get('installed')!r} vs {expected_version!r}"
            )
        if row.get("import_ok") is not True:
            errors.append(f"full ML preflight import failed for {package}")

    if manifest_check.get("status") != "manifest_shape_passed":
        errors.append(f"training manifest shape did not pass: {manifest_check.get('status')!r}")

    dependency_strings = _dependency_strings(training_manifest_data)
    python_specs = [item for item in dependency_strings if item.startswith("python=")]
    pip_entries = _pip_entries(training_manifest_data)
    if training_manifest_data.get("name") != "llamafactory-train":
        errors.append("training manifest name is not llamafactory-train")
    if not any(spec.startswith("python=3.11") or spec.startswith("python=3.12") for spec in python_specs):
        errors.append(f"training manifest Python spec is not 3.11/3.12: {python_specs}")
    if not any("-e" in entry and "./repos/LlamaFactory" in entry for entry in pip_entries):
        errors.append("training manifest does not include editable ./repos/LlamaFactory pip entry")
    if not any("download.pytorch.org/whl/cu130" in entry for entry in pip_entries):
        errors.append("training manifest does not include PyTorch cu130 wheel index")
    if not any(entry.startswith("torch==") and "+cu" in entry for entry in pip_entries):
        errors.append("training manifest does not pin a CUDA torch build")
    for cuda_package in ["torchvision", "torchaudio"]:
        if not any(entry.startswith(f"{cuda_package}==") and "+cu" in entry for entry in pip_entries):
            errors.append(f"training manifest does not pin a CUDA {cuda_package} build")

    selected_training_python = str(training_env_report.get("python", ""))
    selected_cuda_python = str(cuda_report.get("python", ""))
    selected_training_python_norm = _normalise_path_text(selected_training_python)
    selected_cuda_python_norm = _normalise_path_text(selected_cuda_python)
    dedicated_env_marker = "envs\\llamafactory-train\\python.exe"
    historical_gpu_marker = "envs\\new_project\\python.exe"
    if dedicated_env_marker not in selected_training_python_norm:
        errors.append(f"selected training env is not dedicated llamafactory-train: {selected_training_python}")
    if selected_training_python != selected_cuda_python:
        errors.append(
            "training env verify Python and CUDA readiness Python differ: "
            f"{selected_training_python!r} vs {selected_cuda_python!r}"
        )
    if selected_training_python_norm != selected_cuda_python_norm:
        errors.append(
            "training env verify Python and CUDA readiness Python differ after normalisation: "
            f"{selected_training_python_norm!r} vs {selected_cuda_python_norm!r}"
        )
    if training_env_report.get("status") != "PASS":
        errors.append(f"training env verify status is not PASS: {training_env_report.get('status')!r}")
    dedicated_cuda_available = training_env_report.get("import_probe", {}).get("torch_cuda_available") is True
    cuda_readiness_status = cuda_report.get("status")
    if not dedicated_cuda_available:
        warnings.append(
            "dedicated llamafactory-train env is import-clean but not CUDA-ready; "
            "keep using historical GPU smoke evidence as a separate claim."
        )
    if cuda_readiness_status != "cuda_ready_for_smoke":
        warnings.append(
            f"dedicated CUDA readiness is {cuda_readiness_status!r}; "
            "do not claim dedicated clean-room CUDA reproduction."
        )

    full_ml_python = str(full_ml_report.get("python_executable", ""))
    if ".venv_full_ml_cleanroom" not in full_ml_python:
        warnings.append(f"full ML preflight is not from .venv_full_ml_cleanroom: {full_ml_python}")

    training_manifest_name = str(training_manifest_data.get("name", ""))
    boundary_separated = (
        training_manifest_name == "llamafactory-train"
        and dedicated_env_marker in selected_training_python_norm
        and historical_gpu_marker not in selected_training_python_norm
    )
    if not boundary_separated:
        errors.append("dedicated training manifest and selected training env are not clearly separated")

    return {
        "generated_date": date.today().isoformat(),
        "inputs": {
            "requirements": str(requirements),
            "runtime_requirements": str(runtime_requirements),
            "training_manifest": str(training_manifest),
            "full_ml_preflight": str(full_ml_preflight),
            "training_env_verify": str(training_env_verify),
            "training_cuda_readiness": str(training_cuda_readiness),
            "training_manifest_check": str(training_manifest_check),
        },
        "checks": {
            "full_ml_required_packages": sorted(FULL_ML_REQUIRED),
            "runtime_required_packages": sorted(RUNTIME_REQUIRED),
            "runtime_forbidden_heavy_packages": sorted(RUNTIME_FORBIDDEN_HEAVY),
            "full_ml_package_count": len(full_pins),
            "runtime_package_count": len(runtime_pins),
            "training_manifest_name": training_manifest_name,
            "training_manifest_python_specs": python_specs,
            "training_manifest_cuda_torch_target": [
                entry
                for entry in pip_entries
                if entry.startswith(("torch==", "torchvision==", "torchaudio=="))
                or "download.pytorch.org/whl/cu130" in entry
            ],
            "dedicated_training_python": selected_training_python,
            "dedicated_training_torch": training_env_report.get("import_probe", {}).get("torch_version"),
            "dedicated_training_cuda_available": training_env_report.get("import_probe", {}).get("torch_cuda_available"),
            "dedicated_training_boundary": training_env_report.get("training_boundary"),
            "cuda_readiness_status": cuda_report.get("status"),
            "boundary_separated": boundary_separated,
        },
        "errors": errors,
        "warnings": warnings,
        "status": "PASS" if not errors else "FAIL",
        "claim_boundary": {
            "can_claim": [
                "runtime/full-ML/training manifests are separated",
                "dedicated training manifest declares a CUDA torch target",
                "full-ML manifest matches the current clean-room preflight report",
                "dedicated llamafactory-train env is checked separately from historical GPU smoke evidence",
            ],
            "cannot_claim": [
                "declaring a CUDA torch target in the manifest proves the existing env is CUDA-ready",
                "dedicated llamafactory-train clean-room CUDA reproduction is complete",
                "historical new_project GPU smoke evidence proves dedicated llamafactory-train CUDA readiness",
                "cross-machine CUDA/conda reproduction is proven",
            ],
        },
    }


def _write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def _write_markdown(path: Path, payload: dict[str, Any]) -> None:
    lines = [
        "# Environment Manifest Consistency Check",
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
    if payload["errors"]:
        lines.extend(f"- {error}" for error in payload["errors"])
    else:
        lines.append("- None")

    lines.extend(["", "## Warnings", ""])
    if payload["warnings"]:
        lines.extend(f"- {warning}" for warning in payload["warnings"])
    else:
        lines.append("- None")

    lines.extend(["", "## Claim Boundary", "", "Can claim:", ""])
    lines.extend(f"- {item}" for item in payload["claim_boundary"]["can_claim"])
    lines.extend(["", "Cannot claim:", ""])
    lines.extend(f"- {item}" for item in payload["claim_boundary"]["cannot_claim"])

    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    today = date.today().isoformat()
    parser.add_argument("--requirements", default="requirements.txt")
    parser.add_argument("--runtime-requirements", default="requirements-runtime.txt")
    parser.add_argument("--training-manifest", default="environment-llamafactory-train.yml")
    parser.add_argument(
        "--full-ml-preflight",
        default=f"reports/project_verification_full_ml_preflight_{today}.json",
    )
    parser.add_argument(
        "--training-env-verify",
        default=f"reports/llamafactory_training_env_verify_{today}.json",
    )
    parser.add_argument(
        "--training-cuda-readiness",
        default=f"reports/llamafactory_training_cuda_readiness_{today}.json",
    )
    parser.add_argument(
        "--training-manifest-check",
        default=f"reports/llamafactory_training_env_manifest_check_{today}.json",
    )
    parser.add_argument(
        "--report-out",
        default=f"reports/environment_manifest_consistency_{today}.md",
    )
    parser.add_argument(
        "--json-out",
        default=f"reports/environment_manifest_consistency_{today}.json",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    payload = check(
        requirements=Path(args.requirements),
        runtime_requirements=Path(args.runtime_requirements),
        training_manifest=Path(args.training_manifest),
        full_ml_preflight=Path(args.full_ml_preflight),
        training_env_verify=Path(args.training_env_verify),
        training_cuda_readiness=Path(args.training_cuda_readiness),
        training_manifest_check=Path(args.training_manifest_check),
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
