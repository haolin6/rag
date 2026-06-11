"""Assess LlamaFactory clean-room training readiness without running training."""

from __future__ import annotations

import argparse
import importlib.metadata
import json
import re
import subprocess
import sys
import time
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Any

import yaml
from packaging.requirements import Requirement
from packaging.specifiers import SpecifierSet
from packaging.version import Version


REPO_ROOT = Path(__file__).resolve().parents[1]
LLAMAFACTORY_ROOT = REPO_ROOT / "repos" / "LlamaFactory"
LLAMAFACTORY_PYPROJECT = LLAMAFACTORY_ROOT / "pyproject.toml"
CONFIG_DIR = REPO_ROOT / "configs" / "llamafactory"
DATASET_INFO = REPO_ROOT / "data" / "llamafactory" / "dataset_info.json"

CORE_TRAINING_PACKAGES = {
    "torch",
    "transformers",
    "datasets",
    "accelerate",
    "peft",
    "trl",
    "safetensors",
    "tokenizers",
    "numpy",
    "pandas",
    "scipy",
    "pyyaml",
}


@dataclass
class CommandResult:
    returncode: int
    elapsed_seconds: float
    stdout: str
    stderr: str

    @property
    def passed(self) -> bool:
        return self.returncode == 0


def _load_pyproject_text() -> str:
    return LLAMAFACTORY_PYPROJECT.read_text(encoding="utf-8")


def _extract_requires_python(pyproject_text: str) -> str:
    match = re.search(r"requires-python\s*=\s*\"([^\"]+)\"", pyproject_text)
    return match.group(1) if match else ""


def _extract_dependency_strings(pyproject_text: str) -> list[str]:
    match = re.search(r"dependencies\s*=\s*\[(.*?)\]", pyproject_text, flags=re.S)
    if not match:
        return []
    dependencies: list[str] = []
    for raw_line in match.group(1).splitlines():
        line = raw_line.split("#", 1)[0].strip().rstrip(",")
        if not line:
            continue
        if line.startswith('"') and line.endswith('"'):
            dependencies.append(line.strip('"'))
    return dependencies


def _installed_version(package_name: str) -> str | None:
    try:
        return importlib.metadata.version(package_name)
    except importlib.metadata.PackageNotFoundError:
        normalized = package_name.replace("_", "-")
        try:
            return importlib.metadata.version(normalized)
        except importlib.metadata.PackageNotFoundError:
            return None


def _dependency_checks(dependencies: list[str]) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for dependency in dependencies:
        try:
            req = Requirement(dependency)
        except Exception as exc:  # noqa: BLE001
            rows.append(
                {
                    "dependency": dependency,
                    "package": "",
                    "specifier": "",
                    "installed": None,
                    "satisfies": False,
                    "error": f"{type(exc).__name__}: {exc}",
                }
            )
            continue
        installed = _installed_version(req.name)
        satisfies = installed is not None and Version(installed) in req.specifier
        rows.append(
            {
                "dependency": dependency,
                "package": req.name,
                "specifier": str(req.specifier),
                "installed": installed,
                "satisfies": satisfies,
                "is_core_training_package": req.name.lower() in CORE_TRAINING_PACKAGES,
            }
        )
    return rows


def _python_satisfies(specifier: str) -> bool:
    if not specifier:
        return False
    current = Version(".".join(str(part) for part in sys.version_info[:3]))
    return current in SpecifierSet(specifier)


def _load_dataset_info() -> dict[str, Any]:
    return json.loads(DATASET_INFO.read_text(encoding="utf-8"))


def _count_jsonl_rows(path: Path) -> int:
    if not path.exists():
        return 0
    with path.open("r", encoding="utf-8") as handle:
        return sum(1 for line in handle if line.strip())


def _resolve_dataset_file(dataset_dir: Path, file_name: str) -> Path:
    return (dataset_dir / file_name).resolve()


def _config_checks(dataset_info: dict[str, Any]) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for config_path in sorted(CONFIG_DIR.glob("*.yaml")):
        config = yaml.safe_load(config_path.read_text(encoding="utf-8")) or {}
        dataset_name = config.get("dataset", "")
        dataset_dir = Path(str(config.get("dataset_dir", "")))
        dataset_meta = dataset_info.get(dataset_name, {})
        dataset_file = (
            _resolve_dataset_file(dataset_dir, str(dataset_meta.get("file_name", "")))
            if dataset_name and dataset_dir and dataset_meta
            else Path("")
        )
        model_path = Path(str(config.get("model_name_or_path", "")))
        output_dir = Path(str(config.get("output_dir", "")))
        adapter_value = config.get("adapter_name_or_path", "")
        adapter_path = Path(str(adapter_value)) if adapter_value else None
        rows.append(
            {
                "config": str(config_path.relative_to(REPO_ROOT)),
                "stage": config.get("stage", ""),
                "dataset": dataset_name,
                "dataset_registered": bool(dataset_meta),
                "dataset_file": str(dataset_file) if dataset_file != Path("") else "",
                "dataset_file_exists": dataset_file.exists() if dataset_file != Path("") else False,
                "dataset_rows": _count_jsonl_rows(dataset_file) if dataset_file != Path("") else 0,
                "model_path": str(model_path),
                "model_path_exists": model_path.exists(),
                "output_dir": str(output_dir),
                "output_dir_exists": output_dir.exists(),
                "adapter_path": str(adapter_path) if adapter_path else "",
                "adapter_path_exists": adapter_path.exists() if adapter_path else True,
                "max_samples": config.get("max_samples", ""),
                "bf16": config.get("bf16", ""),
            }
        )
    return rows


def _run_import_check(timeout_seconds: int) -> CommandResult:
    started = time.perf_counter()
    command = [
        sys.executable,
        "-c",
        "import sys; sys.path.insert(0, 'repos/LlamaFactory/src'); import llamafactory; import llamafactory.cli; print('LLAMAFACTORY_IMPORT_OK')",
    ]
    completed = subprocess.run(
        command,
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=timeout_seconds,
    )
    return CommandResult(
        returncode=completed.returncode,
        elapsed_seconds=time.perf_counter() - started,
        stdout=completed.stdout,
        stderr=completed.stderr,
    )


def build_payload(import_timeout_seconds: int) -> dict[str, Any]:
    pyproject_text = _load_pyproject_text()
    requires_python = _extract_requires_python(pyproject_text)
    dependencies = _extract_dependency_strings(pyproject_text)
    dependency_checks = _dependency_checks(dependencies)
    core_dependency_checks = [
        row for row in dependency_checks if row.get("is_core_training_package")
    ]
    python_ok = _python_satisfies(requires_python)
    core_deps_ok = all(row["satisfies"] for row in core_dependency_checks)
    dataset_info = _load_dataset_info()
    configs = _config_checks(dataset_info)
    asset_checks_ok = (
        LLAMAFACTORY_ROOT.exists()
        and LLAMAFACTORY_PYPROJECT.exists()
        and DATASET_INFO.exists()
        and bool(configs)
        and all(
            row["dataset_registered"]
            and row["dataset_file_exists"]
            and row["dataset_rows"] > 0
            and row["model_path_exists"]
            and row["adapter_path_exists"]
            for row in configs
        )
    )
    import_check = _run_import_check(import_timeout_seconds)
    if asset_checks_ok and import_check.passed and python_ok and core_deps_ok:
        readiness = "preflight_passed_but_training_not_run"
    elif asset_checks_ok and import_check.passed:
        readiness = "structural_assets_ready_but_environment_spec_mismatch"
    else:
        readiness = "preflight_blocked"

    return {
        "generated_date": date.today().isoformat(),
        "python_executable": sys.executable,
        "python_version": sys.version.replace("\n", " "),
        "llamafactory_root_exists": LLAMAFACTORY_ROOT.exists(),
        "llamafactory_pyproject": str(LLAMAFACTORY_PYPROJECT),
        "requires_python": requires_python,
        "python_satisfies_requires_python": python_ok,
        "dependencies_checked": dependency_checks,
        "core_training_dependencies_ok": core_deps_ok,
        "config_checks": configs,
        "asset_checks_ok": asset_checks_ok,
        "import_check": {
            "returncode": import_check.returncode,
            "elapsed_seconds": import_check.elapsed_seconds,
            "stdout": import_check.stdout,
            "stderr": import_check.stderr,
            "passed": import_check.passed,
        },
        "end_to_end_training_status": "not_run_heavy_boundary",
        "readiness": readiness,
    }


def _write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def _write_markdown(path: Path, payload: dict[str, Any]) -> None:
    lines = [
        "# LlamaFactory Clean-Room Training Preflight",
        "",
        f"Generated date: {payload['generated_date']}",
        f"Python: `{payload['python_executable']}`",
        f"Readiness: `{payload['readiness']}`",
        f"End-to-end training status: `{payload['end_to_end_training_status']}`",
        "",
        "## Summary",
        "",
        "| Check | Value |",
        "| --- | --- |",
        f"| `llamafactory_root_exists` | `{payload['llamafactory_root_exists']}` |",
        f"| `requires_python` | `{payload['requires_python']}` |",
        f"| `python_satisfies_requires_python` | `{payload['python_satisfies_requires_python']}` |",
        f"| `core_training_dependencies_ok` | `{payload['core_training_dependencies_ok']}` |",
        f"| `asset_checks_ok` | `{payload['asset_checks_ok']}` |",
        f"| `import_check_passed` | `{payload['import_check']['passed']}` |",
        "",
        "## Core Training Dependency Checks",
        "",
        "| Package | Specifier | Installed | Satisfies |",
        "| --- | --- | --- | --- |",
    ]
    for row in payload["dependencies_checked"]:
        if not row.get("is_core_training_package"):
            continue
        lines.append(
            f"| `{row['package']}` | `{row['specifier']}` | `{row['installed']}` | `{row['satisfies']}` |"
        )

    lines.extend(["", "## LlamaFactory Config Checks", "", "| Config | Stage | Dataset | Rows | Model Exists | Adapter Exists | Output Exists |", "| --- | --- | --- | --- | --- | --- | --- |"])
    for row in payload["config_checks"]:
        lines.append(
            f"| `{row['config']}` | `{row['stage']}` | `{row['dataset']}` | `{row['dataset_rows']}` | `{row['model_path_exists']}` | `{row['adapter_path_exists']}` | `{row['output_dir_exists']}` |"
        )

    lines.extend(
        [
            "",
            "## Import Check",
            "",
            f"- Passed: `{payload['import_check']['passed']}`",
            f"- Return code: `{payload['import_check']['returncode']}`",
            f"- Elapsed seconds: `{payload['import_check']['elapsed_seconds']:.2f}`",
            "",
            "```text",
            payload["import_check"]["stdout"].strip() or "(no stdout)",
            "```",
        ]
    )
    if payload["import_check"]["stderr"]:
        lines.extend(["", "Stderr:", "", "```text", payload["import_check"]["stderr"].strip(), "```"])

    lines.extend(
        [
            "",
            "## Claim Boundary",
            "",
            "Can claim:",
            "",
            "- LlamaFactory repository, configs, datasets, model path, and historical output directories are present.",
            "- Current Python can import `llamafactory.cli` when `repos/LlamaFactory/src` is placed on `sys.path`.",
            "- A structured preflight report exists for training-readiness discussion.",
            "",
            "Cannot claim:",
            "",
            "- LlamaFactory end-to-end SFT/DPO clean-room training has completed.",
            "- The current `.venv_full_ml_cleanroom` satisfies the upstream LlamaFactory `pyproject.toml` environment spec.",
            "- This preflight proves GPU memory, CUDA training stability, or optimizer/runtime behavior.",
            "",
            "Recommended next action:",
            "",
            "- If training-level reproducibility is required, create a Python 3.11+ clean environment that satisfies LlamaFactory's upstream dependency spec, then run the smallest smoke config first.",
        ]
    )
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--report-out", required=True)
    parser.add_argument("--json-out", required=True)
    parser.add_argument("--import-timeout-seconds", type=int, default=60)
    return parser.parse_args()


def main() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    args = parse_args()
    payload = build_payload(args.import_timeout_seconds)
    _write_json(Path(args.json_out), payload)
    _write_markdown(Path(args.report_out), payload)
    print(f"readiness: {payload['readiness']}")
    print(f"end_to_end_training_status: {payload['end_to_end_training_status']}")
    print(f"wrote markdown report to {args.report_out}")
    print(f"wrote json report to {args.json_out}")


if __name__ == "__main__":
    main()
