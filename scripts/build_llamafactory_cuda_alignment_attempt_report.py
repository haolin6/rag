"""Record a CUDA alignment attempt outcome for the dedicated LlamaFactory env.

This script does not install anything. It snapshots the current post-attempt
state and records whether a prior install attempt completed, timed out, or
failed. The report is evidence for claim boundaries.
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from dataclasses import asdict, dataclass
from datetime import date
from pathlib import Path
from typing import Any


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


def _run(command: list[str], timeout: int = 120) -> CommandResult:
    completed = subprocess.run(
        command,
        cwd=REPO_ROOT,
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


def _read_json(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


def _json_from_stdout(result: CommandResult) -> dict[str, Any]:
    if not result.stdout.strip():
        return {}
    return json.loads(result.stdout.strip().splitlines()[-1])


def build_report(
    *,
    python: Path,
    plan: Path,
    alignment: Path,
    readiness: Path,
    attempt_status: str,
    elapsed_seconds: float,
    residual_process_action: str,
) -> dict[str, Any]:
    torch_probe = _run(
        [
            str(python),
            "-c",
            (
                "import torch, json; "
                "print(json.dumps({'torch': torch.__version__, "
                "'cuda_available': torch.cuda.is_available(), "
                "'cuda_version': torch.version.cuda, "
                "'device_count': torch.cuda.device_count()}))"
            ),
        ]
    )
    pip_check = _run([str(python), "-m", "pip", "check"])
    plan_payload = _read_json(plan)
    alignment_payload = _read_json(alignment)
    readiness_payload = _read_json(readiness)
    torch_state = _json_from_stdout(torch_probe)

    cuda_ready = torch_state.get("cuda_available") is True
    status = "ALIGNED" if attempt_status == "completed" and cuda_ready else "TIMEOUT_NO_ALIGNMENT"
    if attempt_status not in {"timeout", "completed", "failed"}:
        status = "UNKNOWN_ATTEMPT_STATUS"
    elif attempt_status == "failed":
        status = "FAILED_NO_ALIGNMENT" if not cuda_ready else "ALIGNED_AFTER_REPORTED_FAILURE"

    return {
        "generated_date": date.today().isoformat(),
        "status": status,
        "attempt_status": attempt_status,
        "elapsed_seconds": elapsed_seconds,
        "residual_process_action": residual_process_action,
        "python": str(python),
        "plan": str(plan),
        "alignment_report": str(alignment),
        "readiness_report": str(readiness),
        "planned_install_command": plan_payload.get("install_command"),
        "planned_cuda_packages": plan_payload.get("cuda_packages"),
        "post_attempt_torch": torch_state,
        "post_attempt_pip_check_ok": pip_check.passed,
        "post_attempt_alignment_status": alignment_payload.get("alignment_status"),
        "post_attempt_readiness_status": readiness_payload.get("status"),
        "commands": {
            "torch_probe": asdict(torch_probe),
            "pip_check": asdict(pip_check),
        },
        "claim_boundary": {
            "can_claim": [
                "A dedicated CUDA alignment attempt was made and timed out.",
                "The dedicated env remains importable and pip check still passes after cleanup.",
                "The dedicated env is still not CUDA-ready unless post_attempt_torch.cuda_available is true.",
            ],
            "cannot_claim": [
                "The dedicated CUDA alignment completed.",
                "The dedicated env can run GPU training smoke.",
                "The historical GPU env proves this dedicated env is CUDA-ready.",
            ],
        },
    }


def _write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def _write_markdown(path: Path, payload: dict[str, Any]) -> None:
    lines = [
        "# LlamaFactory CUDA Alignment Attempt",
        "",
        f"Generated date: {payload['generated_date']}",
        f"Status: `{payload['status']}`",
        f"Attempt status: `{payload['attempt_status']}`",
        f"Elapsed seconds: `{payload['elapsed_seconds']}`",
        f"Residual process action: `{payload['residual_process_action']}`",
        "",
        "## Post-Attempt State",
        "",
        "| Check | Value |",
        "| --- | --- |",
        f"| `torch` | `{payload['post_attempt_torch'].get('torch')}` |",
        f"| `cuda_available` | `{payload['post_attempt_torch'].get('cuda_available')}` |",
        f"| `cuda_version` | `{payload['post_attempt_torch'].get('cuda_version')}` |",
        f"| `device_count` | `{payload['post_attempt_torch'].get('device_count')}` |",
        f"| `pip_check_ok` | `{payload['post_attempt_pip_check_ok']}` |",
        f"| `alignment_status` | `{payload['post_attempt_alignment_status']}` |",
        f"| `readiness_status` | `{payload['post_attempt_readiness_status']}` |",
        "",
        "## Planned CUDA Packages",
        "",
    ]
    lines.extend(f"- `{package}`" for package in payload.get("planned_cuda_packages") or [])
    lines.extend(["", "## Claim Boundary", "", "Can claim:", ""])
    lines.extend(f"- {item}" for item in payload["claim_boundary"]["can_claim"])
    lines.extend(["", "Cannot claim:", ""])
    lines.extend(f"- {item}" for item in payload["claim_boundary"]["cannot_claim"])
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    today = date.today().isoformat()
    parser.add_argument("--python", default=str(DEFAULT_PYTHON))
    parser.add_argument("--plan", default=f"reports/llamafactory_cuda_alignment_plan_{today}.json")
    parser.add_argument("--alignment", default=f"reports/llamafactory_env_manifest_alignment_{today}.json")
    parser.add_argument("--readiness", default=f"reports/llamafactory_training_cuda_readiness_{today}.json")
    parser.add_argument("--attempt-status", choices=["timeout", "completed", "failed"], required=True)
    parser.add_argument("--elapsed-seconds", type=float, required=True)
    parser.add_argument("--residual-process-action", default="not_applicable")
    parser.add_argument("--json-out", default=f"reports/llamafactory_cuda_alignment_attempt_{today}.json")
    parser.add_argument("--report-out", default=f"reports/llamafactory_cuda_alignment_attempt_{today}.md")
    return parser.parse_args()


def main() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    args = parse_args()
    payload = build_report(
        python=Path(args.python),
        plan=Path(args.plan),
        alignment=Path(args.alignment),
        readiness=Path(args.readiness),
        attempt_status=args.attempt_status,
        elapsed_seconds=args.elapsed_seconds,
        residual_process_action=args.residual_process_action,
    )
    _write_json(Path(args.json_out), payload)
    _write_markdown(Path(args.report_out), payload)
    print(f"status: {payload['status']}")
    print(f"post_attempt_alignment_status: {payload['post_attempt_alignment_status']}")
    print(f"post_attempt_readiness_status: {payload['post_attempt_readiness_status']}")


if __name__ == "__main__":
    main()
