"""Regression-check that review-pack rebuilds preserve reviewer fields."""

from __future__ import annotations

import argparse
import csv
import json
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any


REPO_ROOT = Path(__file__).resolve().parents[1]
LOG_DIR = REPO_ROOT / ".logs"


def _run(command: list[str]) -> None:
    completed = subprocess.run(
        command,
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    if completed.returncode != 0:
        raise RuntimeError(
            "command failed: "
            + subprocess.list2cmdline(command)
            + "\nSTDOUT:\n"
            + completed.stdout
            + "\nSTDERR:\n"
            + completed.stderr
        )


def _read_csv(path: Path) -> list[dict[str, str]]:
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def _find(rows: list[dict[str, str]], case_id: str) -> dict[str, str]:
    for row in rows:
        if row.get("case_id") == case_id:
            return row
    raise ValueError(f"case not found: {case_id}")


def _build_pack(csv_path: Path, report_path: Path) -> None:
    _run(
        [
            sys.executable,
            "-m",
            "src.eval.build_manual_review_pack",
            "--cases",
            "data/eval/agent_dialogue_local_model_quality_v1.jsonl",
            "data/eval/agent_dialogue_boundary_paraphrase_v1.jsonl",
            "--predictions",
            "reports/agent_dialogue_local_model_quality_v1_langchain_local_model_predictions.jsonl",
            "reports/agent_dialogue_boundary_paraphrase_v1_predictions.jsonl",
            "--output-csv",
            str(csv_path),
            "--report-out",
            str(report_path),
        ]
    )


def _build_subset(input_csv: Path, output_csv: Path, report_path: Path) -> None:
    _run(
        [
            sys.executable,
            "-m",
            "src.eval.build_manual_review_subset",
            "--input-csv",
            str(input_csv),
            "--output-csv",
            str(output_csv),
            "--report-out",
            str(report_path),
            "--max-rows",
            "10",
        ]
    )


def _label_case(csv_path: Path, case_id: str, provenance: str) -> None:
    _run(
        [
            sys.executable,
            "-m",
            "src.eval.manual_review_cli",
            "--input-csv",
            str(csv_path),
            "--case-id",
            case_id,
            "--groundedness",
            "2",
            "--citation-support",
            "2",
            "--clarification-or-refusal",
            "2",
            "--domain-routing",
            "2",
            "--overall",
            "yes",
            "--provenance",
            provenance,
            "--write",
        ]
    )


def check() -> dict[str, Any]:
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    errors: list[str] = []
    with tempfile.TemporaryDirectory(prefix="manual_review_preserve_", dir=LOG_DIR) as tmp_dir:
        tmp = Path(tmp_dir)
        full_csv = tmp / "full.csv"
        full_report = tmp / "full.md"
        subset_csv = tmp / "subset.csv"
        subset_report = tmp / "subset.md"

        _build_pack(full_csv, full_report)
        _label_case(full_csv, "local_quality_v1_001", "preserve_full_pack_test")
        _build_pack(full_csv, full_report)
        full_row = _find(_read_csv(full_csv), "local_quality_v1_001")
        if full_row.get("reviewer_provenance") != "preserve_full_pack_test":
            errors.append("full pack rebuild did not preserve reviewer_provenance")
        if full_row.get("reviewer_overall_pass_yes_no") != "yes":
            errors.append("full pack rebuild did not preserve reviewer_overall_pass_yes_no")

        _build_subset(full_csv, subset_csv, subset_report)
        _label_case(subset_csv, "local_quality_v1_003", "preserve_subset_test")
        _build_subset(full_csv, subset_csv, subset_report)
        subset_row = _find(_read_csv(subset_csv), "local_quality_v1_003")
        if subset_row.get("reviewer_provenance") != "preserve_subset_test":
            errors.append("sample10 rebuild did not preserve reviewer_provenance")
        if subset_row.get("reviewer_overall_pass_yes_no") != "yes":
            errors.append("sample10 rebuild did not preserve reviewer_overall_pass_yes_no")

    return {
        "checked": [
            "full_pack_rebuild_preserves_reviewer_fields",
            "sample10_rebuild_preserves_reviewer_fields",
        ],
        "errors": errors,
        "status": "PASS" if not errors else "FAIL",
    }


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json-out", default="")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    payload = check()
    if args.json_out:
        output = Path(args.json_out)
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"status: {payload['status']}")
    if payload["errors"]:
        print("errors:")
        for error in payload["errors"]:
            print(f"- {error}")
        raise SystemExit(1)


if __name__ == "__main__":
    main()
