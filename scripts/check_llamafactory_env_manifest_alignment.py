"""Check installed dedicated LlamaFactory env against the training manifest.

This is a non-heavy reproducibility check. It compares the pip pins declared in
`environment-llamafactory-train.yml` with the packages installed in the selected
Python environment. A CPU torch build when the manifest declares a CUDA torch
target is treated as a known boundary, not as proof of CUDA readiness.
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from dataclasses import asdict, dataclass
from datetime import date
from pathlib import Path
from typing import Any

import yaml


REPO_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_PYTHON = Path.home() / "anaconda3" / "envs" / "llamafactory-train" / "python.exe"


@dataclass
class CommandResult:
    command: list[str]
    returncode: int
    stdout: str
    stderr: str

    @property
    def passed(self) -> bool:
        return self.returncode == 0


def _run(command: list[str], cwd: Path, timeout: int = 120) -> CommandResult:
    env = os.environ.copy()
    env["PYTHONIOENCODING"] = "utf-8"
    completed = subprocess.run(
        command,
        cwd=cwd,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=timeout,
        env=env,
    )
    return CommandResult(
        command=command,
        returncode=completed.returncode,
        stdout=completed.stdout,
        stderr=completed.stderr,
    )


def _load_manifest(path: Path) -> dict[str, Any]:
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    return data if isinstance(data, dict) else {}


def _flatten_pip_entries(manifest: dict[str, Any]) -> list[str]:
    entries: list[str] = []
    dependencies = manifest.get("dependencies", [])
    if not isinstance(dependencies, list):
        return entries
    for dependency in dependencies:
        if isinstance(dependency, dict) and isinstance(dependency.get("pip"), list):
            entries.extend(str(item) for item in dependency["pip"])
    return entries


def _parse_pip_pins(entries: list[str]) -> dict[str, str]:
    pins: dict[str, str] = {}
    for entry in entries:
        stripped = entry.strip()
        if not stripped or stripped.startswith("-") or "==" not in stripped:
            continue
        name, version = stripped.split("==", 1)
        pins[name.strip().lower().replace("_", "-")] = version.strip()
    return pins


def _run_installed_probe(python: Path, packages: list[str], cwd: Path) -> CommandResult:
    code = rf"""
import importlib.metadata as metadata
import json
import sys

packages = {packages!r}
versions = {{}}
for package in packages:
    try:
        versions[package] = metadata.version(package)
    except metadata.PackageNotFoundError:
        versions[package] = None

torch_runtime = {{}}
try:
    import torch
    torch_runtime = {{
        "version": torch.__version__,
        "cuda_available": torch.cuda.is_available(),
        "cuda_version": torch.version.cuda,
        "device_count": torch.cuda.device_count(),
    }}
except Exception as exc:
    torch_runtime = {{
        "version": None,
        "cuda_available": None,
        "cuda_version": None,
        "device_count": None,
        "import_error": type(exc).__name__ + ": " + str(exc),
    }}

payload = {{
    "python_executable": sys.executable,
    "python_version": sys.version,
    "metadata_versions": versions,
    "torch_runtime": torch_runtime,
}}
print(json.dumps(payload, ensure_ascii=False))
"""
    return _run([str(python), "-c", code], cwd)


def _load_json_stdout(result: CommandResult) -> dict[str, Any]:
    if not result.stdout.strip():
        return {}
    return json.loads(result.stdout.strip().splitlines()[-1])


def check(manifest: Path, python: Path, cwd: Path) -> dict[str, Any]:
    manifest_data = _load_manifest(manifest)
    pip_entries = _flatten_pip_entries(manifest_data)
    expected_pins = _parse_pip_pins(pip_entries)
    expected_packages = sorted(expected_pins)
    python_exists = python.exists()
    probe = (
        _run_installed_probe(python, expected_packages, cwd)
        if python_exists
        else CommandResult([str(python)], 1, "", "python not found")
    )
    installed = _load_json_stdout(probe) if probe.passed else {}
    metadata_versions = installed.get("metadata_versions", {})
    torch_runtime = installed.get("torch_runtime", {})

    comparisons: list[dict[str, Any]] = []
    known_mismatches: list[dict[str, Any]] = []
    unexpected_mismatches: list[dict[str, Any]] = []

    for package, expected in expected_pins.items():
        actual_metadata = metadata_versions.get(package)
        actual_runtime = torch_runtime.get("version") if package == "torch" else actual_metadata
        matched = actual_runtime == expected
        comparison = {
            "package": package,
            "expected": expected,
            "actual_metadata": actual_metadata,
            "actual_runtime": actual_runtime,
            "matched": matched,
        }
        comparisons.append(comparison)
        if matched:
            continue
        if package in {"torch", "torchvision", "torchaudio"} and "+cu" in expected:
            known_mismatches.append(comparison)
        else:
            unexpected_mismatches.append(comparison)

    has_cuda_target = any(package == "torch" and "+cu" in version for package, version in expected_pins.items())
    actual_cuda_available = torch_runtime.get("cuda_available")
    if has_cuda_target and actual_cuda_available is True and not known_mismatches and not unexpected_mismatches:
        alignment_status = "aligned_cuda_target"
    elif known_mismatches and not unexpected_mismatches:
        alignment_status = "known_cuda_torch_mismatch"
    elif not known_mismatches and not unexpected_mismatches:
        alignment_status = "aligned_non_cuda_or_metadata_only"
    else:
        alignment_status = "unexpected_manifest_mismatch"

    errors: list[str] = []
    warnings: list[str] = []
    if not python_exists:
        errors.append(f"python not found: {python}")
    if not probe.passed:
        errors.append(f"installed package probe failed: {probe.stderr.strip() or probe.stdout.strip()}")
    if unexpected_mismatches:
        errors.append("unexpected installed package mismatches detected")
    if known_mismatches:
        warnings.append(
            "Manifest declares CUDA PyTorch packages, but the selected env currently does not match those CUDA pins."
        )
    if has_cuda_target and actual_cuda_available is not True:
        warnings.append("Do not claim dedicated CUDA readiness until torch.cuda.is_available() is true.")

    return {
        "generated_date": date.today().isoformat(),
        "status": "PASS" if not errors else "FAIL",
        "alignment_status": alignment_status,
        "manifest": str(manifest),
        "python": str(python),
        "python_exists": python_exists,
        "expected_pins": expected_pins,
        "comparisons": comparisons,
        "known_mismatches": known_mismatches,
        "unexpected_mismatches": unexpected_mismatches,
        "torch_runtime": torch_runtime,
        "errors": errors,
        "warnings": warnings,
        "commands": {"installed_probe": asdict(probe)},
        "claim_boundary": {
            "can_claim": [
                "The dedicated env is compared against the declared training manifest pins.",
                "Known CUDA torch mismatch is explicitly detected instead of hidden.",
            ],
            "cannot_claim": [
                "Manifest pins alone prove the existing environment is CUDA-ready.",
                "A CPU torch build satisfies the CUDA torch target.",
                "Dedicated clean-room SFT/DPO smoke has run from this check.",
            ],
        },
    }


def _write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def _write_markdown(path: Path, payload: dict[str, Any]) -> None:
    lines = [
        "# LlamaFactory Env Manifest Alignment",
        "",
        f"Generated date: {payload['generated_date']}",
        f"Status: `{payload['status']}`",
        f"Alignment status: `{payload['alignment_status']}`",
        f"Manifest: `{payload['manifest']}`",
        f"Python: `{payload['python']}`",
        "",
        "## Comparisons",
        "",
        "| Package | Expected | Actual Metadata | Actual Runtime | Matched |",
        "| --- | --- | --- | --- | --- |",
    ]
    for item in payload["comparisons"]:
        lines.append(
            f"| `{item['package']}` | `{item['expected']}` | `{item['actual_metadata']}` | "
            f"`{item['actual_runtime']}` | `{item['matched']}` |"
        )

    lines.extend(
        [
            "",
            "## Torch Runtime",
            "",
            "| Field | Value |",
            "| --- | --- |",
        ]
    )
    for key, value in payload["torch_runtime"].items():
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
    parser.add_argument("--manifest", default="environment-llamafactory-train.yml")
    parser.add_argument("--python", default=str(DEFAULT_PYTHON))
    parser.add_argument("--json-out", default=f"reports/llamafactory_env_manifest_alignment_{today}.json")
    parser.add_argument("--report-out", default=f"reports/llamafactory_env_manifest_alignment_{today}.md")
    return parser.parse_args()


def main() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    args = parse_args()
    payload = check(manifest=Path(args.manifest), python=Path(args.python), cwd=REPO_ROOT)
    _write_json(Path(args.json_out), payload)
    _write_markdown(Path(args.report_out), payload)
    print(f"status: {payload['status']}")
    print(f"alignment_status: {payload['alignment_status']}")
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
