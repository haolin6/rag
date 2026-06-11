"""Validate historical LlamaFactory GPU smoke evidence at log/result level."""

from __future__ import annotations

import argparse
import json
import math
import re
from datetime import date
from pathlib import Path
from typing import Any

import yaml


REPO_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_REPORT = REPO_ROOT / "reports" / "llamafactory_gpu_smoke_2026-05-06.json"
CONFIGS = {
    "sft": REPO_ROOT / "configs" / "llamafactory" / "qwen3_doc2dial_studentaid_lora_sft_smoke.yaml",
    "dpo": REPO_ROOT / "configs" / "llamafactory" / "qwen3_preference_dpo_smoke.yaml",
}
REQUIRED_LOG_MARKERS = {
    "sft": [
        "LLAMAFACTORY_IMPORT_OK",
        "device: cuda:0",
        "compute dtype: torch.bfloat16",
        "train_runtime",
        "train_samples_per_second",
        "train_steps_per_second",
        "train_loss",
        "eval_loss               =",
    ],
    "dpo": [
        "LLAMAFACTORY_IMPORT_OK",
        "Exported 66 rows",
        "device: cuda:0",
        "compute dtype: torch.bfloat16",
        "train_runtime",
        "train_samples_per_second",
        "train_steps_per_second",
        "train_loss",
        "eval_loss               =",
        "eval_rewards/accuracies =",
    ],
}
TRAIN_METRICS = ["train_runtime", "train_samples_per_second", "train_steps_per_second", "train_loss"]
EVAL_METRICS = {
    "sft": ["eval_loss"],
    "dpo": ["eval_loss", "eval_rewards/accuracies"],
}


def _read_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def _read_yaml(path: Path) -> dict[str, Any]:
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    return data if isinstance(data, dict) else {}


def _normalize(path: str) -> Path:
    candidate = Path(path)
    return candidate if candidate.is_absolute() else REPO_ROOT / candidate


def _almost_equal(left: Any, right: Any, tolerance: float = 1e-3) -> bool:
    try:
        return math.isclose(float(left), float(right), rel_tol=tolerance, abs_tol=tolerance)
    except (TypeError, ValueError):
        return False


def _check_metric(
    errors: list[str],
    stage: str,
    metric: str,
    expected: Any,
    actual: Any,
) -> None:
    if not _almost_equal(expected, actual):
        errors.append(f"{stage}: metric mismatch for {metric}: report={expected!r}, result={actual!r}")


def _extract_log_snippets(log_text: str, markers: list[str]) -> dict[str, str]:
    snippets: dict[str, str] = {}
    lines = log_text.splitlines()
    for marker in markers:
        for line in lines:
            if marker in line:
                snippets[marker] = line.strip()
                break
    return snippets


def _check_stage(stage: str, report: dict[str, Any]) -> dict[str, Any]:
    stage_report = report.get(stage, {})
    errors: list[str] = []
    warnings: list[str] = []

    if stage_report.get("status") != "pass":
        errors.append(f"{stage}: report status is not pass: {stage_report.get('status')!r}")

    log_path = _normalize(str(stage_report.get("log", "")))
    output_dir = _normalize(str(stage_report.get("output_dir", "")))
    config_path = CONFIGS[stage]

    if not log_path.exists():
        errors.append(f"{stage}: log missing: {log_path}")
        log_text = ""
    else:
        log_text = log_path.read_text(encoding="utf-8", errors="replace")

    if not output_dir.exists():
        errors.append(f"{stage}: output dir missing: {output_dir}")

    if not config_path.exists():
        errors.append(f"{stage}: config missing: {config_path}")
        config: dict[str, Any] = {}
    else:
        config = _read_yaml(config_path)

    missing_markers = []
    snippets = _extract_log_snippets(log_text, REQUIRED_LOG_MARKERS[stage])
    for marker in REQUIRED_LOG_MARKERS[stage]:
        if marker not in snippets:
            missing_markers.append(marker)
    if missing_markers:
        errors.append(f"{stage}: missing log markers: {missing_markers}")

    if config.get("stage") != stage:
        errors.append(f"{stage}: config stage mismatch: {config.get('stage')!r}")
    if config.get("do_train") is not True:
        errors.append(f"{stage}: config do_train is not true")
    if config.get("finetuning_type") != "lora":
        errors.append(f"{stage}: config finetuning_type is not lora")
    if config.get("bf16") is not True:
        errors.append(f"{stage}: config bf16 is not true")
    if int(config.get("max_samples", 0) or 0) <= 0:
        errors.append(f"{stage}: config max_samples is not positive")
    config_output = str(config.get("output_dir", "")).replace("\\", "/")
    report_output = str(output_dir).replace("\\", "/")
    if config_output and report_output and config_output not in report_output:
        errors.append(f"{stage}: config output_dir does not match report output_dir")

    train_results_path = output_dir / "train_results.json"
    eval_results_path = output_dir / "eval_results.json"
    adapter_path = output_dir / "adapter_model.safetensors"
    trainer_state_path = output_dir / "trainer_state.json"

    train_results = _read_json(train_results_path) if train_results_path.exists() else {}
    eval_results = _read_json(eval_results_path) if eval_results_path.exists() else {}
    if not train_results_path.exists():
        errors.append(f"{stage}: train_results.json missing")
    if not eval_results_path.exists():
        errors.append(f"{stage}: eval_results.json missing")
    if not adapter_path.exists() or adapter_path.stat().st_size <= 0:
        errors.append(f"{stage}: adapter_model.safetensors missing or empty")
    if not trainer_state_path.exists():
        errors.append(f"{stage}: trainer_state.json missing")

    for metric in TRAIN_METRICS:
        _check_metric(errors, stage, metric, stage_report.get(metric), train_results.get(metric))
    for metric in EVAL_METRICS[stage]:
        report_metric = "eval_rewards_accuracies" if metric == "eval_rewards/accuracies" else metric
        _check_metric(errors, stage, metric, stage_report.get(report_metric), eval_results.get(metric))

    if stage == "dpo":
        expected_rows = stage_report.get("exported_preference_rows")
        match = re.search(r"Exported\s+(\d+)\s+rows", log_text)
        if not match:
            errors.append("dpo: could not find exported preference row count in log")
        elif int(match.group(1)) != int(expected_rows):
            errors.append(
                f"dpo: exported preference row mismatch: report={expected_rows}, log={match.group(1)}"
            )

    return {
        "stage": stage,
        "status": "PASS" if not errors else "FAIL",
        "log": str(log_path),
        "config": str(config_path),
        "output_dir": str(output_dir),
        "log_markers_found": snippets,
        "train_results": train_results,
        "eval_results": eval_results,
        "errors": errors,
        "warnings": warnings,
    }


def check(report_path: Path) -> dict[str, Any]:
    report = _read_json(report_path)
    errors: list[str] = []
    warnings: list[str] = []

    if report.get("status") != "pass":
        errors.append(f"GPU smoke report status is not pass: {report.get('status')!r}")
    selected_env = str(report.get("selected_training_env", ""))
    if "envs\\new_project\\python.exe" not in selected_env:
        errors.append(f"selected training env is not historical new_project: {selected_env}")
    if "clean-room CUDA reproduction remains incomplete" not in str(report.get("cleanroom_boundary", "")):
        warnings.append("cleanroom boundary wording was not found in the GPU smoke report")

    stage_results = [_check_stage("sft", report), _check_stage("dpo", report)]
    for result in stage_results:
        errors.extend(result["errors"])
        warnings.extend(result["warnings"])

    return {
        "generated_date": date.today().isoformat(),
        "report": str(report_path),
        "status": "PASS" if not errors else "FAIL",
        "selected_training_env": selected_env,
        "stage_results": stage_results,
        "errors": errors,
        "warnings": warnings,
        "claim_boundary": {
            "can_claim": [
                "historical new_project GPU smoke evidence is internally consistent",
                "SFT and DPO smoke logs include cuda:0 and bf16 evidence",
                "reported train/eval metrics match output result files",
            ],
            "cannot_claim": [
                "dedicated clean-room CUDA training reproduction is complete",
                "full-scale training quality is proven by smoke metrics",
            ],
        },
    }


def _write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def _write_markdown(path: Path, payload: dict[str, Any]) -> None:
    lines = [
        "# LlamaFactory GPU Smoke Evidence Gate",
        "",
        f"Generated date: {payload['generated_date']}",
        f"Status: `{payload['status']}`",
        f"Report: `{payload['report']}`",
        f"Selected training env: `{payload['selected_training_env']}`",
        "",
        "## Stage Results",
        "",
        "| Stage | Status | Log | Output Dir |",
        "| --- | --- | --- | --- |",
    ]
    for result in payload["stage_results"]:
        lines.append(
            f"| `{result['stage']}` | `{result['status']}` | `{result['log']}` | `{result['output_dir']}` |"
        )
    lines.extend(["", "## Errors", ""])
    lines.extend(f"- {error}" for error in payload["errors"]) if payload["errors"] else lines.append("- None")
    lines.extend(["", "## Warnings", ""])
    lines.extend(f"- {warning}" for warning in payload["warnings"]) if payload["warnings"] else lines.append("- None")
    lines.extend(["", "## Claim Boundary", "", "Can claim:", ""])
    lines.extend(f"- {item}" for item in payload["claim_boundary"]["can_claim"])
    lines.extend(["", "Cannot claim:", ""])
    lines.extend(f"- {item}" for item in payload["claim_boundary"]["cannot_claim"])
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--report", default=str(DEFAULT_REPORT))
    parser.add_argument("--json-out", default="reports/llamafactory_gpu_smoke_evidence_check_2026-05-08.json")
    parser.add_argument("--report-out", default="reports/llamafactory_gpu_smoke_evidence_check_2026-05-08.md")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    payload = check(Path(args.report))
    _write_json(Path(args.json_out), payload)
    _write_markdown(Path(args.report_out), payload)
    print(f"status: {payload['status']}")
    if payload["warnings"]:
        print("warnings:")
        for warning in payload["warnings"]:
            print(f"- {warning}")
    if payload["errors"]:
        print("errors:")
        for error in payload["errors"]:
            print(f"- {error}")
        raise SystemExit(1)


if __name__ == "__main__":
    main()
