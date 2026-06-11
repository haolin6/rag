"""Assess CUDA readiness for the selected LlamaFactory training environment."""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from dataclasses import asdict, dataclass
from datetime import date
from pathlib import Path
from typing import Any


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


def _run(command: list[str], cwd: Path, timeout: int = 60) -> CommandResult:
    completed = subprocess.run(
        command,
        cwd=cwd,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=timeout,
    )
    return CommandResult(
        command=command,
        returncode=completed.returncode,
        stdout=completed.stdout,
        stderr=completed.stderr,
    )


def _probe_torch(python: Path, cwd: Path) -> CommandResult:
    code = r"""
import json
import torch

payload = {
    "torch_version": torch.__version__,
    "torch_cuda_available": torch.cuda.is_available(),
    "torch_cuda_device_count": torch.cuda.device_count(),
    "torch_cuda_version": torch.version.cuda,
    "devices": [],
}
if torch.cuda.is_available():
    for index in range(torch.cuda.device_count()):
        props = torch.cuda.get_device_properties(index)
        payload["devices"].append({
            "index": index,
            "name": props.name,
            "total_memory_mb": round(props.total_memory / 1024 / 1024),
            "major": props.major,
            "minor": props.minor,
        })
print(json.dumps(payload, ensure_ascii=False))
"""
    return _run([str(python), "-c", code], cwd)


def _probe_nvidia_smi(cwd: Path) -> CommandResult:
    return _run(["nvidia-smi"], cwd)


def _parse_nvidia_smi(stdout: str) -> dict[str, Any]:
    driver_match = re.search(r"Driver Version:\s*([0-9.]+)", stdout)
    cuda_match = re.search(r"CUDA Version:\s*([0-9.]+)", stdout)
    gpu_lines = [line for line in stdout.splitlines() if " NVIDIA " in line and "|" in line]
    gpu_names: list[str] = []
    for line in gpu_lines:
        compact = " ".join(line.split())
        match = re.search(r"\|\s*\d+\s+(.+?)\s+WDDM", compact)
        if match:
            gpu_names.append(match.group(1).strip())
    return {
        "driver_version": driver_match.group(1) if driver_match else None,
        "reported_cuda_version": cuda_match.group(1) if cuda_match else None,
        "gpu_names": gpu_names,
    }


def _load_json_from_stdout(result: CommandResult) -> dict[str, Any]:
    if not result.stdout.strip():
        return {}
    try:
        return json.loads(result.stdout.strip().splitlines()[-1])
    except json.JSONDecodeError:
        return {"parse_error": result.stdout}


def assess(python: Path, cwd: Path) -> dict[str, Any]:
    python_exists = python.exists()
    nvidia_result = _probe_nvidia_smi(cwd)
    torch_result = _probe_torch(python, cwd) if python_exists else CommandResult([str(python)], 1, "", "python not found")
    nvidia = _parse_nvidia_smi(nvidia_result.stdout) if nvidia_result.passed else {}
    torch_payload = _load_json_from_stdout(torch_result)

    nvidia_visible = nvidia_result.passed and bool(nvidia.get("gpu_names") or nvidia.get("driver_version"))
    torch_cuda_available = bool(torch_payload.get("torch_cuda_available"))
    torch_version = str(torch_payload.get("torch_version", ""))
    torch_is_cpu_build = "+cpu" in torch_version.lower() or torch_payload.get("torch_cuda_version") is None

    if not nvidia_visible:
        status = "no_nvidia_driver_visible"
        recommendation = "Do not run GPU smoke; check NVIDIA driver visibility first."
    elif torch_cuda_available:
        status = "cuda_ready_for_smoke"
        recommendation = "Run the smallest SFT smoke before any DPO smoke."
    elif torch_is_cpu_build:
        status = "gpu_visible_but_torch_cpu_only"
        recommendation = "Install a CUDA-enabled torch build in the dedicated env before claiming GPU training readiness."
    else:
        status = "gpu_visible_but_torch_cuda_unavailable"
        recommendation = "Investigate torch/CUDA compatibility before running training smoke."

    return {
        "generated_date": date.today().isoformat(),
        "status": status,
        "python": str(python),
        "python_exists": python_exists,
        "nvidia_smi_visible": nvidia_visible,
        "nvidia": nvidia,
        "torch": torch_payload,
        "torch_is_cpu_build": torch_is_cpu_build,
        "recommendation": recommendation,
        "commands": {
            "nvidia_smi": asdict(nvidia_result),
            "torch_probe": asdict(torch_result),
        },
    }


def _write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def _write_markdown(path: Path, payload: dict[str, Any]) -> None:
    nvidia = payload["nvidia"]
    torch_payload = payload["torch"]
    lines = [
        "# LlamaFactory Training CUDA Readiness",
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
        f"| `nvidia_smi_visible` | `{payload['nvidia_smi_visible']}` |",
        f"| `nvidia_driver_version` | `{nvidia.get('driver_version')}` |",
        f"| `nvidia_reported_cuda_version` | `{nvidia.get('reported_cuda_version')}` |",
        f"| `gpu_names` | `{', '.join(nvidia.get('gpu_names', [])) or 'n/a'}` |",
        f"| `torch_version` | `{torch_payload.get('torch_version')}` |",
        f"| `torch_cuda_available` | `{torch_payload.get('torch_cuda_available')}` |",
        f"| `torch_cuda_device_count` | `{torch_payload.get('torch_cuda_device_count')}` |",
        f"| `torch_cuda_version` | `{torch_payload.get('torch_cuda_version')}` |",
        f"| `torch_is_cpu_build` | `{payload['torch_is_cpu_build']}` |",
        "",
        "## Recommendation",
        "",
        payload["recommendation"],
        "",
        "## Claim Boundary",
        "",
        "- This report checks local hardware visibility and torch CUDA availability in the selected training env.",
        "- It does not install or modify torch.",
        "- It does not run SFT or DPO training.",
        "- If status is `gpu_visible_but_torch_cpu_only`, the project can claim a visible NVIDIA GPU and a verified CPU torch training env, but not GPU training readiness.",
    ]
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
    payload = assess(Path(args.python), Path.cwd())
    _write_json(Path(args.json_out), payload)
    _write_markdown(Path(args.report_out), payload)
    print(f"status: {payload['status']}")
    print(f"recommendation: {payload['recommendation']}")
    print(f"wrote markdown report to {args.report_out}")
    print(f"wrote json report to {args.json_out}")


if __name__ == "__main__":
    main()
