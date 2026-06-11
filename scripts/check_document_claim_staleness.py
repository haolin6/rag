"""Audit docs/interview materials for stale or unsynced claim wording.

This script is intentionally non-blocking: stale documentation is expected while
engineering evidence is still moving. It exits 0 and writes a report that the
final documentation pass can use as a checklist.
"""

from __future__ import annotations

import argparse
import json
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Any


REPO_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_TARGETS = [
    "README.md",
    "docs/project_handbook.md",
    "docs/verification_matrix.md",
    "docs/interview_gap_backlog.md",
    "docs/project_completion_audit.md",
    "docs/manual_quality_review_protocol.md",
    "docs/manual_quality_review_handoff.md",
    "docs/manual_quality_review_sample10_quickstart.md",
    "docs/environment_reproducibility.md",
    "docs/llamafactory_training_env_decision.md",
    "docs/llamafactory_training_smoke_plan.md",
    "reports/interview/claim_boundary_cheat_sheet.md",
    "reports/interview/5分钟现场演示脚本.md",
    "reports/interview/面试Q&A.md",
    "reports/interview/README.md",
]
STALE_PATTERNS = [
    {
        "id": "full48_unscored",
        "patterns": [
            "fully_scored_rows = 0",
            "48 行 full pack 仍",
            "48 行 full pack 人工质量审查标签未填写",
            "48-row full pack still",
            "full pack remains unscored",
            "no_completed_human_labels",
        ],
        "current_state": "Full 48-row pack is now assistant-assisted source-check reviewed with fully_scored_rows=48.",
    },
    {
        "id": "sample10_only",
        "patterns": [
            "sample10 可以替代 48 行 full pack",
            "sample10 等价于 48 行 full pack",
            "下一步再决定是否扩到 48 行",
            "是否继续把 sample10 流程扩展到 48 行 full pack",
            "如需更强 claim，还需要 owner 确认或扩到 48 行 full pack",
        ],
        "current_state": "Sample10 remains useful, but full48 assisted review has now been completed.",
    },
    {
        "id": "outdated_training_env_recommendation",
        "patterns": [
            "create_dedicated_py311_or_py312_training_env",
            "Recommendation: `create_dedicated_py311_or_py312_training_env`",
            "`llamafactory_training_env_recommendation = create_dedicated_py311_or_py312_training_env`",
        ],
        "current_state": (
            "Dedicated llamafactory-train now exists and is import-clean, but is CPU-only; "
            "current recommendation is dedicated_env_import_ready_but_cpu_only_use_historical_gpu_for_current_smoke."
        ),
    },
    {
        "id": "latest_gate_missing_context",
        "patterns": [
            "environment_manifest_consistency",
            "environment_reproducibility_claim_policy",
            "llamafactory_env_manifest_alignment",
            "llamafactory_historical_gpu_env_manifest_alignment",
            "llamafactory_env_boundary_regression",
            "langchain_local_model_gate",
            "llamafactory_gpu_smoke_evidence",
            "manual_quality_review_full48_provenance_check",
        ],
        "current_state": "Latest gates should be referenced in final handbook / verification matrix / claim-boundary sync.",
        "mode": "missing_marker",
    },
]
LATEST_GATE_MARKERS = [
    "environment_manifest_consistency",
    "environment_reproducibility_claim_policy",
    "llamafactory_env_manifest_alignment",
    "llamafactory_historical_gpu_env_manifest_alignment",
    "llamafactory_env_boundary_regression",
    "langchain_local_model_gate",
    "llamafactory_gpu_smoke_evidence",
    "manual_quality_review_full48_provenance_check",
]
MARKER_REQUIRED_FILES = [
    "docs/project_handbook.md",
    "docs/verification_matrix.md",
    "docs/interview_gap_backlog.md",
    "reports/interview/claim_boundary_cheat_sheet.md",
    "reports/interview/5分钟现场演示脚本.md",
    "reports/interview/面试Q&A.md",
]


@dataclass
class Finding:
    file: str
    line: int
    finding_type: str
    pattern_id: str
    text: str
    current_state: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "file": self.file,
            "line": self.line,
            "finding_type": self.finding_type,
            "pattern_id": self.pattern_id,
            "text": self.text,
            "current_state": self.current_state,
        }


def _read_lines(relative_path: str) -> list[str]:
    path = REPO_ROOT / relative_path
    if not path.exists():
        return []
    return path.read_text(encoding="utf-8", errors="replace").splitlines()


def _scan_stale_patterns(targets: list[str]) -> list[Finding]:
    findings: list[Finding] = []
    stale_groups = [group for group in STALE_PATTERNS if group.get("mode") != "missing_marker"]
    for relative_path in targets:
        lines = _read_lines(relative_path)
        for line_number, line in enumerate(lines, start=1):
            for group in stale_groups:
                for pattern in group["patterns"]:
                    if pattern in line:
                        findings.append(
                            Finding(
                                file=relative_path,
                                line=line_number,
                                finding_type="stale_claim",
                                pattern_id=str(group["id"]),
                                text=line.strip(),
                                current_state=str(group["current_state"]),
                            )
                        )
                        break
    return findings


def _scan_missing_markers(files: list[str]) -> list[Finding]:
    findings: list[Finding] = []
    for relative_path in files:
        text = "\n".join(_read_lines(relative_path))
        if not text:
            findings.append(
                Finding(
                    file=relative_path,
                    line=0,
                    finding_type="missing_file",
                    pattern_id="required_doc_missing",
                    text="",
                    current_state="Required documentation file is missing.",
                )
            )
            continue
        for marker in LATEST_GATE_MARKERS:
            if marker not in text:
                findings.append(
                    Finding(
                        file=relative_path,
                        line=0,
                        finding_type="missing_latest_gate_marker",
                        pattern_id=marker,
                        text="",
                        current_state=f"Expected final doc sync marker missing: {marker}",
                    )
                )
    return findings


def check(targets: list[str]) -> dict[str, Any]:
    stale_findings = _scan_stale_patterns(targets)
    missing_marker_findings = _scan_missing_markers(MARKER_REQUIRED_FILES)
    findings = stale_findings + missing_marker_findings
    by_file: dict[str, int] = {}
    by_type: dict[str, int] = {}
    for finding in findings:
        by_file[finding.file] = by_file.get(finding.file, 0) + 1
        by_type[finding.finding_type] = by_type.get(finding.finding_type, 0) + 1

    return {
        "generated_date": date.today().isoformat(),
        "status": "STALE" if findings else "SYNCED",
        "target_count": len(targets),
        "finding_count": len(findings),
        "by_file": dict(sorted(by_file.items())),
        "by_type": dict(sorted(by_type.items())),
        "findings": [finding.to_dict() for finding in findings],
        "claim_boundary": (
            "This audit does not edit documentation. It only identifies stale wording "
            "or missing references after newer engineering gates were added."
        ),
    }


def _write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def _write_markdown(path: Path, payload: dict[str, Any]) -> None:
    lines = [
        "# Document Claim Staleness Audit",
        "",
        f"Generated date: {payload['generated_date']}",
        f"Status: `{payload['status']}`",
        f"Finding count: `{payload['finding_count']}`",
        "",
        "## Findings By Type",
        "",
        "| Type | Count |",
        "| --- | --- |",
    ]
    for finding_type, count in payload["by_type"].items():
        lines.append(f"| `{finding_type}` | `{count}` |")
    lines.extend(["", "## Findings", "", "| File | Line | Type | Pattern | Current State | Text |", "| --- | --- | --- | --- | --- | --- |"])
    for finding in payload["findings"]:
        text = str(finding["text"]).replace("|", "\\|")
        current = str(finding["current_state"]).replace("|", "\\|")
        lines.append(
            f"| `{finding['file']}` | `{finding['line']}` | `{finding['finding_type']}` | "
            f"`{finding['pattern_id']}` | {current} | {text} |"
        )
    if not payload["findings"]:
        lines.append("| n/a | n/a | n/a | n/a | n/a | n/a |")
    lines.extend(["", "## Claim Boundary", "", payload["claim_boundary"]])
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    today = date.today().isoformat()
    parser.add_argument("--targets", nargs="*", default=DEFAULT_TARGETS)
    parser.add_argument("--json-out", default=f"reports/document_claim_staleness_{today}.json")
    parser.add_argument("--report-out", default=f"reports/document_claim_staleness_{today}.md")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    payload = check(args.targets)
    _write_json(REPO_ROOT / args.json_out, payload)
    _write_markdown(REPO_ROOT / args.report_out, payload)
    print(f"status: {payload['status']}")
    print(f"finding_count: {payload['finding_count']}")
    print(f"wrote markdown report to {args.report_out}")
    print(f"wrote json report to {args.json_out}")


if __name__ == "__main__":
    main()
