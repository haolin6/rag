"""Assess local options for creating a LlamaFactory clean training environment."""

from __future__ import annotations

import argparse
import importlib.metadata
import json
import subprocess
import sys
import time
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Any

from packaging.specifiers import SpecifierSet
from packaging.version import Version


REPO_ROOT = Path(__file__).resolve().parents[1]
ANACONDA_ROOT = Path(r"C:\Users\haolin6\anaconda3")
KNOWN_INTERPRETERS = [
    ANACONDA_ROOT / "python.exe",
    ANACONDA_ROOT / "envs" / "llamafactory-train" / "python.exe",
    ANACONDA_ROOT / "envs" / "new_project" / "python.exe",
    ANACONDA_ROOT / "envs" / "minimind" / "python.exe",
    REPO_ROOT / ".venv_full_ml_cleanroom" / "Scripts" / "python.exe",
]
TRAINING_PACKAGES = ["torch", "transformers", "datasets", "accelerate", "peft", "trl"]
LLAMAFACTORY_PYTHON_SPEC = ">=3.11.0"


@dataclass
class CommandResult:
    command: list[str]
    returncode: int | None
    elapsed_seconds: float
    stdout: str
    stderr: str
    error: str = ""

    @property
    def passed(self) -> bool:
        return self.returncode == 0 and not self.error


def _run(command: list[str], timeout_seconds: int = 30) -> CommandResult:
    started = time.perf_counter()
    try:
        completed = subprocess.run(
            command,
            cwd=REPO_ROOT,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout_seconds,
        )
    except Exception as exc:  # noqa: BLE001
        return CommandResult(
            command=command,
            returncode=None,
            elapsed_seconds=time.perf_counter() - started,
            stdout="",
            stderr="",
            error=f"{type(exc).__name__}: {exc}",
        )
    return CommandResult(
        command=command,
        returncode=completed.returncode,
        elapsed_seconds=time.perf_counter() - started,
        stdout=completed.stdout,
        stderr=completed.stderr,
    )


def _inspect_python(python_path: Path) -> dict[str, Any]:
    if not python_path.exists():
        return {"path": str(python_path), "exists": False}
    code = (
        "import importlib.util, json, sys; "
        f"mods={TRAINING_PACKAGES!r}; "
        "packages={m: importlib.util.find_spec(m) is not None for m in mods}; "
        "torch_info={'version': None, 'cuda_available': None, 'cuda_version': None, "
        "'device_count': None, 'import_error': ''}; "
        "\nif packages.get('torch'):\n"
        "    try:\n"
        "        import torch\n"
        "        torch_info.update({'version': torch.__version__, "
        "'cuda_available': torch.cuda.is_available(), "
        "'cuda_version': torch.version.cuda, "
        "'device_count': torch.cuda.device_count()})\n"
        "    except Exception as exc:\n"
        "        torch_info['import_error'] = type(exc).__name__ + ': ' + str(exc)\n"
        "print(json.dumps({'executable': sys.executable, 'version': sys.version, "
        "'version_info': list(sys.version_info[:3]), "
        "'packages': packages, 'torch': torch_info}, ensure_ascii=False))"
    )
    result = _run([str(python_path), "-c", code])
    payload: dict[str, Any] = {
        "path": str(python_path),
        "exists": True,
        "inspection_returncode": result.returncode,
        "inspection_error": result.error,
        "stderr": result.stderr,
    }
    if result.passed:
        data = json.loads(result.stdout)
        version = Version(".".join(str(part) for part in data["version_info"]))
        payload.update(
            {
                "executable": data["executable"],
                "version": data["version"],
                "version_short": str(version),
                "satisfies_llamafactory_python": version in SpecifierSet(LLAMAFACTORY_PYTHON_SPEC),
                "training_packages_present": data["packages"],
                "all_training_packages_present": all(data["packages"].values()),
                "torch": data.get("torch", {}),
            }
        )
    return payload


def _conda_checks() -> list[dict[str, Any]]:
    commands = [
        ["conda", "--version"],
        ["conda", "env", "list"],
        ["conda", "--no-plugins", "env", "list"],
    ]
    checks = []
    for command in commands:
        result = _run(command, timeout_seconds=60)
        checks.append(
            {
                "command": command,
                "returncode": result.returncode,
                "passed": result.passed,
                "elapsed_seconds": result.elapsed_seconds,
                "stdout": result.stdout,
                "stderr": result.stderr,
                "error": result.error,
            }
        )
    return checks


def build_payload() -> dict[str, Any]:
    interpreters = [_inspect_python(path) for path in KNOWN_INTERPRETERS]
    conda_checks = _conda_checks()
    base = interpreters[0]
    dedicated = interpreters[1]
    historical_gpu = interpreters[2]
    current_full_ml = interpreters[4]

    dedicated_ready = (
        dedicated.get("exists")
        and dedicated.get("satisfies_llamafactory_python")
        and dedicated.get("all_training_packages_present")
    )
    dedicated_cuda_ready = dedicated_ready and dedicated.get("torch", {}).get("cuda_available") is True
    historical_gpu_ready = (
        historical_gpu.get("exists")
        and historical_gpu.get("all_training_packages_present")
        and historical_gpu.get("torch", {}).get("cuda_available") is True
    )

    if dedicated_cuda_ready:
        recommendation = "dedicated_env_ready_for_smallest_sft_smoke"
    elif dedicated_ready:
        recommendation = "dedicated_env_import_ready_but_cpu_only_use_historical_gpu_for_current_smoke"
    elif historical_gpu_ready:
        recommendation = "use_historical_gpu_env_for_current_smoke_create_or_fix_dedicated_cuda_later"
    elif base.get("satisfies_llamafactory_python") and not base.get("all_training_packages_present"):
        recommendation = "create_dedicated_py311_or_py312_training_env"
    elif current_full_ml.get("all_training_packages_present") and not current_full_ml.get("satisfies_llamafactory_python"):
        recommendation = "do_not_reuse_py310_full_ml_venv_for_llamafactory_training"
    else:
        recommendation = "manual_review_required"

    return {
        "generated_date": date.today().isoformat(),
        "llamafactory_python_spec": LLAMAFACTORY_PYTHON_SPEC,
        "interpreters": interpreters,
        "conda_checks": conda_checks,
        "recommendation": recommendation,
        "decision": {
            "should_pollute_base_env": False,
            "should_install_in_current_py310_full_ml_venv": False,
            "preferred_next_env": "Dedicated llamafactory-train env for reproducibility; historical new_project env only for current GPU smoke evidence.",
            "reason": (
                "Dedicated llamafactory-train now exists and passes package/import checks, but its torch build is CPU-only. "
                "Historical new_project has CUDA torch and remains valid for historical smoke evidence, not for clean-room CUDA reproduction."
            ),
        },
    }


def _write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def _format_command(command: list[str]) -> str:
    return subprocess.list2cmdline(command)


def _short(text: str, max_chars: int = 1200) -> str:
    if len(text) <= max_chars:
        return text
    return text[:max_chars] + "\n...[truncated]..."


def _write_markdown(path: Path, payload: dict[str, Any]) -> None:
    lines = [
        "# LlamaFactory Training Environment Options",
        "",
        f"Generated date: {payload['generated_date']}",
        f"LlamaFactory Python spec: `{payload['llamafactory_python_spec']}`",
        f"Recommendation: `{payload['recommendation']}`",
        "",
        "## Interpreter Candidates",
        "",
        "| Path | Exists | Version | Satisfies Python Spec | Training Packages Present | Torch | CUDA Available |",
        "| --- | --- | --- | --- | --- | --- | --- |",
    ]
    for item in payload["interpreters"]:
        torch_info = item.get("torch", {})
        lines.append(
            "| `{path}` | `{exists}` | `{version}` | `{satisfies}` | `{packages}` | `{torch}` | `{cuda}` |".format(
                path=item["path"],
                exists=item.get("exists"),
                version=item.get("version_short", ""),
                satisfies=item.get("satisfies_llamafactory_python", ""),
                packages=item.get("training_packages_present", ""),
                torch=torch_info.get("version", ""),
                cuda=torch_info.get("cuda_available", ""),
            )
        )

    lines.extend(["", "## Conda Command Checks", "", "| Command | Passed | Return Code | Note |", "| --- | --- | --- | --- |"])
    for check in payload["conda_checks"]:
        note = (check.get("stderr") or check.get("stdout") or check.get("error") or "").strip().splitlines()
        lines.append(
            f"| `{_format_command(check['command'])}` | `{check['passed']}` | `{check['returncode']}` | `{_short(note[0] if note else '')}` |"
        )

    lines.extend(
        [
            "",
            "## Decision",
            "",
            f"- Should pollute base env: `{payload['decision']['should_pollute_base_env']}`",
            f"- Should install in current Python 3.10 full-ML venv: `{payload['decision']['should_install_in_current_py310_full_ml_venv']}`",
            f"- Preferred next env: `{payload['decision']['preferred_next_env']}`",
            f"- Reason: {payload['decision']['reason']}",
            "",
            "## Claim Boundary",
            "",
            "Can claim:",
            "",
            "- Local interpreter options have been assessed.",
            "- Dedicated `llamafactory-train` exists and can be assessed separately from historical GPU envs.",
            "- Base Anaconda Python is new enough for LlamaFactory's Python spec, but is not an isolated training environment.",
            "- Current Python 3.10 full-ML venv should not be reused for upstream LlamaFactory training.",
            "- Historical `new_project` can support historical GPU smoke evidence if its torch CUDA probe is true.",
            "",
            "Cannot claim:",
            "",
            "- Dedicated `llamafactory-train` is CUDA-ready when its torch probe is CPU-only.",
            "- Historical `new_project` GPU evidence proves dedicated clean-room CUDA reproduction.",
            "- LlamaFactory SFT/DPO smoke training has run in the dedicated env.",
            "- Conda environment management works inside the current Codex sandbox.",
        ]
    )
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--report-out", required=True)
    parser.add_argument("--json-out", required=True)
    return parser.parse_args()


def main() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    args = parse_args()
    payload = build_payload()
    _write_json(Path(args.json_out), payload)
    _write_markdown(Path(args.report_out), payload)
    print(f"recommendation: {payload['recommendation']}")
    print(f"wrote markdown report to {args.report_out}")
    print(f"wrote json report to {args.json_out}")


if __name__ == "__main__":
    main()
