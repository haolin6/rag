"""Build a safe plan for aligning dedicated LlamaFactory CUDA packages.

The script does not install anything. It reads the dedicated manifest and the
current manifest-alignment report, then emits the exact command sequence and
claim boundary for a future controlled CUDA alignment attempt.
"""

from __future__ import annotations

import argparse
import json
from datetime import date
from pathlib import Path
from typing import Any

import yaml


REPO_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_PYTHON = Path.home() / "anaconda3" / "envs" / "llamafactory-train" / "python.exe"


def _read_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def _load_manifest(path: Path) -> dict[str, Any]:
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


def _expected_cuda_packages(entries: list[str]) -> list[str]:
    packages: list[str] = []
    for entry in entries:
        stripped = entry.strip()
        if stripped.startswith(("torch==", "torchvision==", "torchaudio==")) and "+cu" in stripped:
            packages.append(stripped)
    return packages


def build_plan(manifest: Path, alignment_report: Path, python: Path) -> dict[str, Any]:
    manifest_data = _load_manifest(manifest)
    entries = _pip_entries(manifest_data)
    cuda_packages = _expected_cuda_packages(entries)
    index_entries = [entry for entry in entries if "download.pytorch.org/whl/cu130" in entry]
    alignment = _read_json(alignment_report)

    install_command = [
        str(python),
        "-m",
        "pip",
        "install",
        "--upgrade",
        "--force-reinstall",
        "--index-url",
        "https://download.pytorch.org/whl/cu130",
        "--no-deps",
        "--retries",
        "10",
        "--timeout",
        "120",
        "--progress-bar",
        "off",
        *cuda_packages,
    ]
    postcheck_commands = [
        [
            str(python),
            "-c",
            (
                "import torch, json; "
                "print(json.dumps({'torch': torch.__version__, "
                "'cuda_available': torch.cuda.is_available(), "
                "'cuda_version': torch.version.cuda, "
                "'device_count': torch.cuda.device_count(), "
                "'device_name': torch.cuda.get_device_name(0) if torch.cuda.is_available() else None}))"
            ),
        ],
        [str(python), "-m", "pip", "check"],
        [
            ".venv_full_ml_cleanroom\\Scripts\\python.exe",
            "scripts\\check_llamafactory_env_manifest_alignment.py",
            "--manifest",
            str(manifest),
            "--python",
            str(python),
            "--json-out",
            f"reports\\llamafactory_env_manifest_alignment_{date.today().isoformat()}.json",
            "--report-out",
            f"reports\\llamafactory_env_manifest_alignment_{date.today().isoformat()}.md",
        ],
        [
            ".venv_full_ml_cleanroom\\Scripts\\python.exe",
            "scripts\\run_project_verification.py",
            "--python",
            ".venv_full_ml_cleanroom\\Scripts\\python.exe",
            "--llamafactory-python",
            str(python),
        ],
    ]

    known_mismatches = alignment.get("known_mismatches", [])
    ready_to_attempt = (
        bool(cuda_packages)
        and bool(index_entries)
        and alignment.get("status") == "PASS"
        and alignment.get("alignment_status") == "known_cuda_torch_mismatch"
        and len(known_mismatches) >= 1
    )

    return {
        "generated_date": date.today().isoformat(),
        "status": "READY_TO_ATTEMPT" if ready_to_attempt else "NOT_READY",
        "manifest": str(manifest),
        "alignment_report": str(alignment_report),
        "python": str(python),
        "current_alignment_status": alignment.get("alignment_status"),
        "cuda_index_entries": index_entries,
        "cuda_packages": cuda_packages,
        "known_mismatches": known_mismatches,
        "install_command": install_command,
        "postcheck_commands": postcheck_commands,
        "recommended_timeout_minutes": 60,
        "risk_controls": [
            "Run only after confirming no pip/python install process is still active.",
            "Use a long timeout because CUDA wheels are large and the previous install attempt timed out.",
            "After install, verify torch.cuda.is_available(), pip check, manifest alignment, and full verifier.",
            "If install times out, re-check current torch state and do not claim dedicated CUDA readiness.",
        ],
        "claim_boundary": {
            "can_claim": [
                "A deterministic CUDA alignment command sequence is documented.",
                "The current mismatch is known and testable.",
            ],
            "cannot_claim": [
                "The dedicated env has been aligned until the install and postchecks pass.",
                "The historical GPU env proves this dedicated env is CUDA-ready.",
            ],
        },
    }


def _format_command(command: list[str]) -> str:
    return " ".join(f'"{part}"' if " " in part else part for part in command)


def _write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def _write_markdown(path: Path, payload: dict[str, Any]) -> None:
    lines = [
        "# LlamaFactory CUDA Alignment Plan",
        "",
        f"Generated date: {payload['generated_date']}",
        f"Status: `{payload['status']}`",
        f"Current alignment status: `{payload['current_alignment_status']}`",
        "",
        "## CUDA Packages",
        "",
    ]
    lines.extend(f"- `{package}`" for package in payload["cuda_packages"])

    lines.extend(["", "## Install Command", "", "```powershell", _format_command(payload["install_command"]), "```"])

    lines.extend(["", "## Postcheck Commands", ""])
    for command in payload["postcheck_commands"]:
        lines.extend(["```powershell", _format_command(command), "```", ""])

    lines.extend(["## Risk Controls", ""])
    lines.extend(f"- {item}" for item in payload["risk_controls"])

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
    parser.add_argument(
        "--alignment-report",
        default=f"reports/llamafactory_env_manifest_alignment_{today}.json",
    )
    parser.add_argument("--json-out", default=f"reports/llamafactory_cuda_alignment_plan_{today}.json")
    parser.add_argument("--report-out", default=f"reports/llamafactory_cuda_alignment_plan_{today}.md")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    payload = build_plan(
        manifest=Path(args.manifest),
        alignment_report=Path(args.alignment_report),
        python=Path(args.python),
    )
    _write_json(Path(args.json_out), payload)
    _write_markdown(Path(args.report_out), payload)
    print(f"status: {payload['status']}")
    print(f"current_alignment_status: {payload['current_alignment_status']}")
    print(f"wrote markdown report to {args.report_out}")
    print(f"wrote json report to {args.json_out}")


if __name__ == "__main__":
    main()
