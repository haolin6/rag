"""Verify the selected LlamaFactory training environment without running training."""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Any


DEFAULT_PYTHON = Path.home() / "anaconda3" / "envs" / "llamafactory-train" / "python.exe"
CORE_PACKAGES = ["torch", "transformers", "accelerate", "peft", "trl", "datasets", "llamafactory"]


@dataclass
class CommandResult:
    command: list[str]
    returncode: int
    stdout: str
    stderr: str

    @property
    def passed(self) -> bool:
        return self.returncode == 0


def _run(command: list[str], cwd: Path) -> CommandResult:
    env = os.environ.copy()
    llamafactory_src = cwd / "repos" / "LlamaFactory" / "src"
    current_pythonpath = env.get("PYTHONPATH", "")
    env["PYTHONPATH"] = (
        str(llamafactory_src)
        if not current_pythonpath
        else str(llamafactory_src) + os.pathsep + current_pythonpath
    )
    completed = subprocess.run(
        command,
        cwd=cwd,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=180,
        env=env,
    )
    return CommandResult(
        command=command,
        returncode=completed.returncode,
        stdout=completed.stdout,
        stderr=completed.stderr,
    )


def _run_import_probe(python: Path, cwd: Path) -> CommandResult:
    code = r"""
import importlib.metadata as metadata
import json
import sys

import accelerate
import datasets
import peft
import torch
import transformers
import trl
import llamafactory
import llamafactory.cli

packages = ["torch", "transformers", "accelerate", "peft", "trl", "datasets", "llamafactory"]
versions = {}
for package in packages:
    try:
        versions[package] = metadata.version(package)
    except metadata.PackageNotFoundError:
        versions[package] = "source_import" if package == "llamafactory" else "not_installed"

payload = {
    "python_executable": sys.executable,
    "python_version": sys.version,
    "package_versions": versions,
    "torch_version": torch.__version__,
    "torch_cuda_available": torch.cuda.is_available(),
    "torch_cuda_device_count": torch.cuda.device_count(),
}
print(json.dumps(payload, ensure_ascii=False))
"""
    return _run([str(python), "-c", code], cwd)


def _run_pip_check(python: Path, cwd: Path) -> CommandResult:
    return _run([str(python), "-m", "pip", "check"], cwd)


def _load_json_from_stdout(result: CommandResult) -> dict[str, Any]:
    if not result.stdout.strip():
        return {}
    try:
        return json.loads(result.stdout.strip().splitlines()[-1])
    except json.JSONDecodeError:
        return {"parse_error": result.stdout}


def verify(python: Path, cwd: Path) -> dict[str, Any]:
    python_exists = python.exists()
    import_result = _run_import_probe(python, cwd) if python_exists else CommandResult([str(python)], 1, "", "python not found")
    pip_check_result = _run_pip_check(python, cwd) if python_exists else CommandResult([str(python), "-m", "pip", "check"], 1, "", "python not found")
    import_payload = _load_json_from_stdout(import_result)
    scripts_dir = python.parent / "Scripts"
    cli_path = scripts_dir / "llamafactory-cli.exe"
    lmf_path = scripts_dir / "lmf.exe"
    source_path = cwd / "repos" / "LlamaFactory" / "src" / "llamafactory" / "cli.py"

    missing_packages = [
        package
        for package in CORE_PACKAGES
        if import_payload.get("package_versions", {}).get(package) in {None, "not_installed"}
    ]
    import_ok = import_result.passed and not missing_packages
    pip_check_ok = pip_check_result.passed
    cli_exists = cli_path.exists() or lmf_path.exists()
    source_cli_exists = source_path.exists()
    cli_or_source_exists = cli_exists or source_cli_exists
    cuda_available = bool(import_payload.get("torch_cuda_available"))
    status = "PASS" if python_exists and import_ok and pip_check_ok and cli_or_source_exists else "FAIL"
    training_boundary = "cuda_available_not_training_run" if cuda_available else "cpu_torch_import_only_training_smoke_not_verified"

    return {
        "generated_date": date.today().isoformat(),
        "status": status,
        "python": str(python),
        "python_exists": python_exists,
        "import_ok": import_ok,
        "pip_check_ok": pip_check_ok,
        "cli_exists": cli_exists,
        "source_cli_exists": source_cli_exists,
        "cli_or_source_exists": cli_or_source_exists,
        "cli_path": str(cli_path),
        "lmf_path": str(lmf_path),
        "source_cli_path": str(source_path),
        "missing_packages": missing_packages,
        "training_boundary": training_boundary,
        "import_probe": import_payload,
        "commands": {
            "import_probe": import_result.__dict__,
            "pip_check": pip_check_result.__dict__,
        },
    }


def _write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def _write_markdown(path: Path, payload: dict[str, Any]) -> None:
    versions = payload.get("import_probe", {}).get("package_versions", {})
    lines = [
        "# LlamaFactory Training Environment Verification",
        "",
        f"Generated date: {payload['generated_date']}",
        f"Status: `{payload['status']}`",
        f"Python: `{payload['python']}`",
        "",
        "## Summary",
        "",
        "| Item | Value |",
        "| --- | --- |",
        f"| `python_exists` | `{payload['python_exists']}` |",
        f"| `import_ok` | `{payload['import_ok']}` |",
        f"| `pip_check_ok` | `{payload['pip_check_ok']}` |",
        f"| `cli_exists` | `{payload['cli_exists']}` |",
        f"| `source_cli_exists` | `{payload['source_cli_exists']}` |",
        f"| `cli_or_source_exists` | `{payload['cli_or_source_exists']}` |",
        f"| `torch_cuda_available` | `{payload.get('import_probe', {}).get('torch_cuda_available')}` |",
        f"| `torch_cuda_device_count` | `{payload.get('import_probe', {}).get('torch_cuda_device_count')}` |",
        f"| `training_boundary` | `{payload['training_boundary']}` |",
        "",
        "## Package Versions",
        "",
        "| Package | Version |",
        "| --- | --- |",
    ]
    for package in CORE_PACKAGES:
        lines.append(f"| `{package}` | `{versions.get(package, 'n/a')}` |")

    lines.extend(
        [
            "",
            "## Pip Check",
            "",
            "```text",
            payload["commands"]["pip_check"]["stdout"].strip() or payload["commands"]["pip_check"]["stderr"].strip(),
            "```",
            "",
            "## Claim Boundary",
            "",
            "- This report verifies the selected Python environment, core package imports, CLI/source availability, and `pip check`.",
            "- It does not prove SFT or DPO training has run.",
            "- If `torch_cuda_available = False`, do not claim GPU training readiness from this report.",
        ]
    )
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--python", default=str(DEFAULT_PYTHON))
    parser.add_argument("--report-out", required=True)
    parser.add_argument("--json-out", required=True)
    return parser.parse_args()


def main() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    args = parse_args()
    payload = verify(Path(args.python), Path.cwd())
    _write_json(Path(args.json_out), payload)
    _write_markdown(Path(args.report_out), payload)
    print(f"status: {payload['status']}")
    print(f"import_ok: {payload['import_ok']}")
    print(f"pip_check_ok: {payload['pip_check_ok']}")
    print(f"training_boundary: {payload['training_boundary']}")
    print(f"wrote markdown report to {args.report_out}")
    print(f"wrote json report to {args.json_out}")
    raise SystemExit(0 if payload["status"] == "PASS" else 1)


if __name__ == "__main__":
    main()
