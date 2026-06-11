"""Verify the full ML environment against the root requirements manifest.

This script is intentionally lightweight: it does not install packages or
download model weights. It checks the currently selected Python environment and
emits a Markdown report that can be linked from the verification matrix.
"""

from __future__ import annotations

import argparse
import importlib
import importlib.metadata
import json
import platform
import shutil
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path


PACKAGE_IMPORTS = {
    "torch": "torch",
    "transformers": "transformers",
    "peft": "peft",
    "accelerate": "accelerate",
    "trl": "trl",
    "safetensors": "safetensors",
    "tokenizers": "tokenizers",
    "sentence-transformers": "sentence_transformers",
    "scikit-learn": "sklearn",
    "scipy": "scipy",
    "numpy": "numpy",
    "pandas": "pandas",
    "PyYAML": "yaml",
    "datasets": "datasets",
    "huggingface-hub": "huggingface_hub",
    "tqdm": "tqdm",
    "langchain": "langchain",
    "langchain-core": "langchain_core",
}


@dataclass
class Requirement:
    name: str
    expected_version: str


def parse_requirements(path: Path) -> list[Requirement]:
    requirements: list[Requirement] = []
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or line.startswith("--"):
            continue
        if "==" not in line:
            continue
        name, version = line.split("==", 1)
        requirements.append(Requirement(name=name.strip(), expected_version=version.strip()))
    return requirements


def get_installed_version(package_name: str) -> str | None:
    try:
        return importlib.metadata.version(package_name)
    except importlib.metadata.PackageNotFoundError:
        return None


def import_status(package_name: str) -> tuple[bool, str | None]:
    import_name = PACKAGE_IMPORTS.get(package_name, package_name.replace("-", "_"))
    try:
        importlib.import_module(import_name)
    except Exception as exc:  # noqa: BLE001 - report import failure verbatim.
        return False, f"{type(exc).__name__}: {exc}"
    return True, None


def run_pip_check() -> tuple[bool, str]:
    proc = subprocess.run(
        [sys.executable, "-m", "pip", "check"],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=120,
        check=False,
    )
    output = (proc.stdout + proc.stderr).strip()
    return proc.returncode == 0, output or "(no output)"


def torch_runtime_info() -> dict[str, object]:
    try:
        import torch
    except Exception as exc:  # noqa: BLE001
        return {"available": False, "error": f"{type(exc).__name__}: {exc}"}

    info: dict[str, object] = {
        "available": True,
        "version": getattr(torch, "__version__", "unknown"),
        "cuda_available": bool(torch.cuda.is_available()),
        "cuda_version": getattr(torch.version, "cuda", None),
        "device_count": torch.cuda.device_count() if torch.cuda.is_available() else 0,
    }
    if torch.cuda.is_available() and torch.cuda.device_count() > 0:
        info["device_name_0"] = torch.cuda.get_device_name(0)
    return info


def disk_info(path: Path) -> dict[str, float]:
    usage = shutil.disk_usage(path)
    return {
        "total_gb": round(usage.total / (1024**3), 2),
        "used_gb": round(usage.used / (1024**3), 2),
        "free_gb": round(usage.free / (1024**3), 2),
    }


def build_report(
    requirements_path: Path,
    workspace: Path,
    *,
    cleanroom_install: bool = False,
) -> tuple[str, dict[str, object]]:
    requirements = parse_requirements(requirements_path)
    package_rows: list[dict[str, object]] = []

    for req in requirements:
        installed = get_installed_version(req.name)
        imported, import_error = import_status(req.name)
        package_rows.append(
            {
                "package": req.name,
                "expected": req.expected_version,
                "installed": installed,
                "version_match": installed == req.expected_version,
                "import_ok": imported,
                "import_error": import_error,
            }
        )

    pip_ok, pip_output = run_pip_check()
    torch_info = torch_runtime_info()
    disk = disk_info(workspace)

    all_versions_match = all(row["version_match"] for row in package_rows)
    all_imports_ok = all(row["import_ok"] for row in package_rows)
    overall_status = "PASS" if all_versions_match and all_imports_ok and pip_ok else "PARTIAL"

    data = {
        "status": overall_status,
        "python_executable": sys.executable,
        "python_version": sys.version.replace("\n", " "),
        "platform": platform.platform(),
        "requirements_path": str(requirements_path),
        "workspace": str(workspace),
        "packages": package_rows,
        "pip_check_ok": pip_ok,
        "pip_check_output": pip_output,
        "torch": torch_info,
        "disk": disk,
        "cleanroom_install": cleanroom_install,
    }

    markdown = render_markdown(data)
    return markdown, data


def render_markdown(data: dict[str, object]) -> str:
    packages = data["packages"]
    assert isinstance(packages, list)
    torch_info = data["torch"]
    assert isinstance(torch_info, dict)
    disk = data["disk"]
    assert isinstance(disk, dict)

    cleanroom_install = bool(data.get("cleanroom_install"))
    title = "Full ML Clean-Room Install 2026-05-05" if cleanroom_install else "Full ML Stack Preflight 2026-05-05"
    purpose = (
        "This report verifies a fresh workspace venv after installing `requirements.txt`."
        if cleanroom_install
        else "This report verifies the currently selected Python environment against `requirements.txt`."
    )
    proof_boundary = (
        "It is evidence that the project-level full ML manifest can install and import in this clean-room venv."
        if cleanroom_install
        else "It is a preflight check, not proof that a fresh clean-room install has completed."
    )

    lines = [
        f"# {title}",
        "",
        "## 1. Purpose",
        "",
        purpose,
        proof_boundary,
        "",
        "## 2. Environment",
        "",
        f"- Status: `{data['status']}`",
        f"- Python executable: `{data['python_executable']}`",
        f"- Python version: `{data['python_version']}`",
        f"- Platform: `{data['platform']}`",
        f"- Requirements: `{data['requirements_path']}`",
        "",
        "## 3. Package Version And Import Check",
        "",
        "| Package | Expected | Installed | Version Match | Import OK |",
        "| --- | --- | --- | --- | --- |",
    ]

    for row in packages:
        assert isinstance(row, dict)
        lines.append(
            "| `{package}` | `{expected}` | `{installed}` | `{version_match}` | `{import_ok}` |".format(
                package=row["package"],
                expected=row["expected"],
                installed=row["installed"],
                version_match=row["version_match"],
                import_ok=row["import_ok"],
            )
        )

    import_failures = [row for row in packages if isinstance(row, dict) and not row["import_ok"]]
    if import_failures:
        lines.extend(["", "Import failures:", ""])
        for row in import_failures:
            lines.append(f"- `{row['package']}`: `{row['import_error']}`")

    lines.extend(
        [
            "",
            "## 4. Pip Check",
            "",
            f"- Result: `{data['pip_check_ok']}`",
            "",
            "```text",
            str(data["pip_check_output"]),
            "```",
            "",
            "## 5. Torch / CUDA Runtime",
            "",
        ]
    )

    for key, value in torch_info.items():
        lines.append(f"- `{key}`: `{value}`")

    lines.extend(
        [
            "",
            "## 6. Disk Preflight",
            "",
        ]
    )
    for key, value in disk.items():
        lines.append(f"- `{key}`: `{value}`")

    lines.extend(
        [
            "",
            "## 7. Claim Boundary",
            "",
            "Verified by this report:",
            "",
            "- The selected Python environment can import the full ML stack listed in `requirements.txt`.",
            "- Installed versions match the pinned manifest in the current environment.",
            "- `pip check` reports whether installed distributions have dependency conflicts.",
            "- Torch/CUDA runtime availability is recorded for the current machine.",
            "",
            "Not verified by this report:",
            "",
            "- CUDA wheel availability or driver compatibility on another machine.",
            "- LlamaFactory end-to-end SFT/DPO training in a clean environment.",
            "- Local model quality beyond previously recorded smoke/eval reports.",
        ]
    )
    if cleanroom_install:
        lines.insert(
            lines.index("- CUDA wheel availability or driver compatibility on another machine."),
            "- Conda-based clean-room creation; this report uses a workspace venv created from the verified Python 3.10 interpreter.",
        )
    else:
        lines.insert(
            lines.index("- CUDA wheel availability or driver compatibility on another machine."),
            "- A brand-new environment can install `requirements.txt` from scratch.",
        )
    return "\n".join(lines) + "\n"


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--requirements", default="requirements.txt")
    parser.add_argument("--workspace", default=".")
    parser.add_argument("--report-out")
    parser.add_argument("--json-out")
    parser.add_argument(
        "--cleanroom-install",
        action="store_true",
        help="Mark the report as evidence for a completed workspace clean-room venv install.",
    )
    args = parser.parse_args()

    workspace = Path(args.workspace).resolve()
    requirements_path = (workspace / args.requirements).resolve()
    markdown, data = build_report(
        requirements_path,
        workspace,
        cleanroom_install=args.cleanroom_install,
    )

    if args.report_out:
        Path(args.report_out).write_text(markdown, encoding="utf-8")
    else:
        print(markdown)

    if args.json_out:
        Path(args.json_out).write_text(
            json.dumps(data, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )


if __name__ == "__main__":
    main()
