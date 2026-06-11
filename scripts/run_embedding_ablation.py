from __future__ import annotations

import argparse
import csv
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[1]


@dataclass(frozen=True)
class EvalJob:
    name: str
    command: str
    cases: Path | None
    metric_file: Path
    output_file: Path
    details_file: Path


def _run(job: EvalJob, common_args: list[str]) -> int:
    cmd = [
        sys.executable,
        "-m",
        "src.runtime.cli",
        job.command,
        *common_args,
        "--output-path",
        str(job.output_file),
        "--metrics-out",
        str(job.metric_file),
        "--details-out",
        str(job.details_file),
    ]
    if job.cases is not None:
        cmd.extend(["--cases", str(job.cases)])
    completed = subprocess.run(cmd, cwd=REPO_ROOT, check=False)  # noqa: S603
    return completed.returncode


def _read_metrics(path: Path) -> dict[str, str]:
    with path.open("r", encoding="utf-8", newline="") as handle:
        return {row["metric"]: row["value"] for row in csv.DictReader(handle)}


def _write_summary(path: Path, rows: list[dict[str, str]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fieldnames = ["suite", "backend", "query_expansion_mode", "status", "primary_metric", "primary_value"]
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def _primary_metric(command: str, cases_name: str) -> str:
    if command == "eval-router":
        return "domain_accuracy"
    if command == "eval-retrieval":
        return "source_all_hit_at_k"
    if "boundary" in cases_name:
        return "citation_support_rate"
    return "final_task_success_rate"


def main() -> None:
    parser = argparse.ArgumentParser(description="Run TF-IDF vs dense embedding ablation evals.")
    parser.add_argument("--sentence-transformer-model", default="")
    parser.add_argument("--output-dir", default="reports/embedding_ablation")
    parser.add_argument("--include-dense", action="store_true")
    args = parser.parse_args()

    output_dir = Path(args.output_dir)
    dense_model = Path(args.sentence_transformer_model) if args.sentence_transformer_model else None
    dense_enabled = bool(args.include_dense and dense_model and dense_model.exists())
    if args.include_dense and not dense_enabled:
        print("dense embedding skipped: provide an existing --sentence-transformer-model path")

    suites = [
        ("router", "eval-router", None),
        ("agent_main", "eval-agent", Path("data/eval/agent_dialogue_eval_v1.jsonl")),
        ("agent_boundary", "eval-agent", Path("data/eval/agent_dialogue_boundary_v1.jsonl")),
        ("agent_short_query", "eval-agent", Path("data/eval/agent_dialogue_short_query_v1.jsonl")),
        ("retrieval_boundary", "eval-retrieval", Path("data/eval/agent_dialogue_boundary_v1.jsonl")),
        ("retrieval_short_query", "eval-retrieval", Path("data/eval/agent_dialogue_short_query_v1.jsonl")),
    ]
    matrix: list[tuple[str, list[str]]] = [
        ("tfidf", ["--embedding-backend", "tfidf"]),
    ]
    if dense_enabled and dense_model is not None:
        matrix.append(
            (
                "sentence-transformers",
                [
                    "--embedding-backend",
                    "sentence-transformers",
                    "--sentence-transformer-model",
                    str(dense_model),
                ],
            )
        )

    summary_rows: list[dict[str, str]] = []
    for backend_name, backend_args in matrix:
        for expansion_mode in ("adaptive", "full", "none"):
            common_args = [
                *backend_args,
                "--agent-backend",
                "native",
                "--response-mode",
                "template",
                "--query-expansion-mode",
                expansion_mode,
            ]
            for suite_name, command, cases in suites:
                stem = f"{suite_name}_{backend_name}_{expansion_mode}"
                job = EvalJob(
                    name=stem,
                    command=command,
                    cases=cases,
                    metric_file=output_dir / f"{stem}_report.csv",
                    output_file=output_dir / f"{stem}_predictions.jsonl",
                    details_file=output_dir / f"{stem}_details.jsonl",
                )
                status = "pass" if _run(job, common_args) == 0 else "fail"
                primary = _primary_metric(command, suite_name)
                value = ""
                if status == "pass":
                    value = _read_metrics(job.metric_file).get(primary, "")
                summary_rows.append(
                    {
                        "suite": suite_name,
                        "backend": backend_name,
                        "query_expansion_mode": expansion_mode,
                        "status": status,
                        "primary_metric": primary,
                        "primary_value": value,
                    }
                )

    _write_summary(output_dir / "summary.csv", summary_rows)
    print(output_dir / "summary.csv")


if __name__ == "__main__":
    main()
