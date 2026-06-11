"""Run the interview demo smoke path and write a reproducible report."""

from __future__ import annotations

import argparse
import csv
import json
import os
import subprocess
import sys
import time
from dataclasses import asdict, dataclass
from datetime import date
from pathlib import Path
from typing import Any


REPO_ROOT = Path(__file__).resolve().parents[1]
REPORTS_DIR = REPO_ROOT / "reports"


@dataclass
class StepResult:
    name: str
    command: list[str]
    returncode: int
    elapsed_seconds: float
    stdout: str
    stderr: str

    @property
    def passed(self) -> bool:
        return self.returncode == 0


def _shorten(text: str, max_chars: int = 4000) -> str:
    if len(text) <= max_chars:
        return text
    return text[:max_chars] + "\n...[truncated]..."


def _format_command(command: list[str]) -> str:
    return subprocess.list2cmdline(command)


def _run_step(name: str, command: list[str], timeout_seconds: int) -> StepResult:
    started = time.perf_counter()
    env = os.environ.copy()
    env["PYTHONIOENCODING"] = "utf-8"
    completed = subprocess.run(
        command,
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=timeout_seconds,
        env=env,
    )
    elapsed = time.perf_counter() - started
    return StepResult(
        name=name,
        command=command,
        returncode=completed.returncode,
        elapsed_seconds=elapsed,
        stdout=completed.stdout,
        stderr=completed.stderr,
    )


def _read_metrics_csv(path: Path) -> dict[str, str]:
    if not path.exists():
        return {}
    metrics: dict[str, str] = {}
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        for row in reader:
            metric = row.get("metric")
            value = row.get("value")
            if metric:
                metrics[metric] = value or ""
    return metrics


def _required_artifacts() -> list[Path]:
    return [
        REPO_ROOT / "docs" / "project_handbook.md",
        REPO_ROOT / "docs" / "verification_matrix.md",
        REPO_ROOT / "reports" / "local_model_quality_eval_v1_2026-05-05.md",
        REPO_ROOT / "reports" / "interview" / "claim_boundary_cheat_sheet.md",
        REPO_ROOT / "reports" / "interview" / "5分钟现场演示脚本.md",
    ]


def _build_steps(args: argparse.Namespace) -> list[tuple[str, list[str]]]:
    python = args.python
    router_report = REPORTS_DIR / "interview_demo_router_report.csv"
    router_predictions = REPORTS_DIR / "interview_demo_router_predictions.jsonl"
    router_details = REPORTS_DIR / "interview_demo_router_details.jsonl"
    boundary_report = REPORTS_DIR / "interview_demo_boundary_paraphrase_report.csv"
    boundary_predictions = REPORTS_DIR / "interview_demo_boundary_paraphrase_predictions.jsonl"
    boundary_details = REPORTS_DIR / "interview_demo_boundary_paraphrase_details.jsonl"

    return [
        (
            "single_domain_medicare_chat",
            [
                python,
                "-m",
                "src.runtime.cli",
                "chat",
                "--agent-backend",
                "langchain",
                "--embedding-backend",
                "tfidf",
                "--mode",
                "routed",
                "--query",
                "Medicare Part B 晚注册会不会罚钱？",
                "--debug",
            ],
        ),
        (
            "cross_domain_fallback_chat",
            [
                python,
                "-m",
                "src.runtime.cli",
                "chat",
                "--agent-backend",
                "langchain",
                "--embedding-backend",
                "tfidf",
                "--mode",
                "routed",
                "--query",
                "我 65 岁准备退休，想知道该先办社保退休金还是先看 Medicare 投保。",
                "--debug",
            ],
        ),
        (
            "domain_router_eval",
            [
                python,
                "-m",
                "src.runtime.cli",
                "eval-router",
                "--embedding-backend",
                "tfidf",
                "--output-path",
                str(router_predictions),
                "--metrics-out",
                str(router_report),
                "--details-out",
                str(router_details),
            ],
        ),
        (
            "paraphrase_boundary_eval",
            [
                python,
                "-m",
                "src.runtime.cli",
                "eval-agent",
                "--agent-backend",
                "langchain",
                "--embedding-backend",
                "tfidf",
                "--cases",
                str(REPO_ROOT / "data" / "eval" / "agent_dialogue_boundary_paraphrase_v1.jsonl"),
                "--output-path",
                str(boundary_predictions),
                "--metrics-out",
                str(boundary_report),
                "--details-out",
                str(boundary_details),
            ],
        ),
    ]


def _write_json_report(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def _write_markdown_report(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    lines = [
        "# Interview Demo Runner Report",
        "",
        f"Generated date: {payload['generated_date']}",
        f"Python: `{payload['python']}`",
        f"Overall status: `{payload['overall_status']}`",
        "",
        "## Purpose",
        "",
        "This runner executes the reproducible subset of the 5-minute interview demo: one single-domain routed chat, one cross-domain fallback chat, router eval, and paraphrase-boundary eval.",
        "",
        "It intentionally does not run heavy local-model generation or LlamaFactory training. Those remain evidence-report paths, not live-demo prerequisites.",
        "",
        "## Required Artifact Check",
        "",
        "| Artifact | Exists |",
        "| --- | --- |",
    ]
    for item in payload["required_artifacts"]:
        lines.append(f"| `{item['path']}` | `{item['exists']}` |")

    lines.extend(["", "## Metrics", ""])
    for name, metrics in payload["metrics"].items():
        lines.append(f"### {name}")
        if metrics:
            lines.extend(["", "| Metric | Value |", "| --- | --- |"])
            for metric, value in metrics.items():
                lines.append(f"| `{metric}` | `{value}` |")
        else:
            lines.append("")
            lines.append("No metrics file was produced.")
        lines.append("")

    lines.extend(["## Step Results", ""])
    for step in payload["steps"]:
        lines.extend(
            [
                f"### {step['name']}",
                "",
                f"- Status: `{'passed' if step['returncode'] == 0 else 'failed'}`",
                f"- Return code: `{step['returncode']}`",
                f"- Elapsed seconds: `{step['elapsed_seconds']:.2f}`",
                "",
                "Command:",
                "",
                "```powershell",
                _format_command(step["command"]),
                "```",
                "",
                "Stdout:",
                "",
                "```text",
                _shorten(step["stdout"]),
                "```",
            ]
        )
        if step["stderr"]:
            lines.extend(["", "Stderr:", "", "```text", _shorten(step["stderr"]), "```"])
        lines.append("")

    path.write_text("\n".join(lines), encoding="utf-8")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    today = date.today().isoformat()
    parser.add_argument(
        "--python",
        default=sys.executable,
        help="Python executable used to run src.runtime.cli commands.",
    )
    parser.add_argument(
        "--report-out",
        default=str(REPORTS_DIR / f"interview_demo_runner_{today}.md"),
        help="Markdown report output path.",
    )
    parser.add_argument(
        "--json-out",
        default=str(REPORTS_DIR / f"interview_demo_runner_{today}.json"),
        help="JSON report output path.",
    )
    parser.add_argument("--timeout-seconds", type=int, default=120)
    return parser.parse_args()


def main() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    args = parse_args()

    artifact_checks = [
        {"path": str(path.relative_to(REPO_ROOT)), "exists": path.exists()}
        for path in _required_artifacts()
    ]

    steps: list[StepResult] = []
    for name, command in _build_steps(args):
        print(f"running {name}...")
        steps.append(_run_step(name, command, args.timeout_seconds))

    metrics = {
        "domain_router_eval": _read_metrics_csv(REPORTS_DIR / "interview_demo_router_report.csv"),
        "paraphrase_boundary_eval": _read_metrics_csv(
            REPORTS_DIR / "interview_demo_boundary_paraphrase_report.csv"
        ),
    }
    overall_passed = all(item["exists"] for item in artifact_checks) and all(step.passed for step in steps)
    payload: dict[str, Any] = {
        "generated_date": date.today().isoformat(),
        "python": args.python,
        "overall_status": "passed" if overall_passed else "failed",
        "required_artifacts": artifact_checks,
        "metrics": metrics,
        "steps": [asdict(step) for step in steps],
    }
    _write_json_report(Path(args.json_out), payload)
    _write_markdown_report(Path(args.report_out), payload)

    print(f"wrote markdown report to {args.report_out}")
    print(f"wrote json report to {args.json_out}")
    raise SystemExit(0 if overall_passed else 1)


if __name__ == "__main__":
    main()
