"""Classify active goal gaps into engineering vs final documentation work.

This check does not mark the goal complete. It verifies whether the remaining
open gaps in `goal_completion_audit` are limited to final documentation/interview
sync, while engineering evidence gates are already verified.
"""

from __future__ import annotations

import argparse
import json
from datetime import date
from pathlib import Path
from typing import Any


DOC_SYNC_REQUIREMENTS = {
    "Maintain handbook / verification matrix / interview backlog as the control-plane docs.",
    "Verification matrix maps claims to commands, reports, and boundaries.",
    "Each iteration log records what changed, what is still missing, and the interview learning point.",
    "Interview materials exist and stay consistent with verified claims.",
}

ENGINEERING_REQUIREMENTS = {
    "Dependencies and environment manifests are reproducible and not conflated.",
    "LangChain + local-model path has explicit evidence and claim boundary.",
    "Unified architecture explains training loop plus four-domain routed-agent expansion.",
    "Boundary and failure cases are represented in eval/demo evidence.",
    "Evidence traceability has a verifier, claim gate, and artifact hash manifest.",
    "Manual/assisted answer quality review is claim-safe.",
    "Training evidence covers SFT/DPO/tool-router claims without overstating RL or clean-room training.",
}


def _read_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def classify(audit_path: Path) -> dict[str, Any]:
    audit = _read_json(audit_path)
    checklist = audit.get("checklist", [])
    open_gaps = audit.get("open_gaps", [])

    by_requirement = {
        str(item.get("requirement")): item
        for item in checklist
        if isinstance(item, dict) and item.get("requirement")
    }
    open_requirements = {
        str(item.get("requirement"))
        for item in open_gaps
        if isinstance(item, dict) and item.get("requirement")
    }

    audit_complete = audit.get("overall_status") == "COMPLETE" and not open_gaps
    unexpected_open = sorted(open_requirements - DOC_SYNC_REQUIREMENTS)
    missing_doc_open = [] if audit_complete else sorted(DOC_SYNC_REQUIREMENTS - open_requirements)
    engineering_not_verified = sorted(
        requirement
        for requirement in ENGINEERING_REQUIREMENTS
        if by_requirement.get(requirement, {}).get("status") != "verified"
    )
    unknown_requirements = sorted(set(by_requirement) - DOC_SYNC_REQUIREMENTS - ENGINEERING_REQUIREMENTS)

    status = "PASS"
    errors: list[str] = []
    warnings: list[str] = []
    if unexpected_open:
        errors.append(f"unexpected non-document open gaps: {unexpected_open}")
    if engineering_not_verified:
        errors.append(f"engineering requirements are not verified: {engineering_not_verified}")
    if unknown_requirements:
        warnings.append(f"unknown requirements not classified: {unknown_requirements}")
    if missing_doc_open:
        warnings.append(f"expected doc-sync gaps are not open: {missing_doc_open}")
    if errors:
        status = "FAIL"

    if status == "PASS" and audit_complete:
        remaining_work_class = "none_goal_complete"
    elif status == "PASS" and not unexpected_open:
        remaining_work_class = "final_documentation_sync_only"
    else:
        remaining_work_class = "mixed_or_engineering_gaps"
    can_claim = [
        "Engineering evidence gates are verified according to the current goal audit.",
    ]
    cannot_claim = [
        "Dedicated clean-room CUDA is complete beyond the explicit boundary.",
    ]
    if audit_complete:
        can_claim.insert(0, "The active goal audit is complete and has no open gaps.")
        can_claim.append("Documentation and interview materials are synchronized with the latest gate markers.")
    else:
        can_claim.insert(0, "The remaining active-goal gaps are limited to final documentation/interview synchronization.")
        cannot_claim.extend(
            [
                "The active goal is complete.",
                "Documentation and interview materials are already synchronized.",
            ]
        )
    return {
        "generated_date": date.today().isoformat(),
        "status": status,
        "audit": str(audit_path),
        "audit_overall_status": audit.get("overall_status"),
        "remaining_work_class": remaining_work_class,
        "open_gap_count": len(open_gaps),
        "doc_sync_open_gaps": sorted(open_requirements & DOC_SYNC_REQUIREMENTS),
        "unexpected_open_gaps": unexpected_open,
        "engineering_verified_requirements": sorted(
            requirement
            for requirement in ENGINEERING_REQUIREMENTS
            if by_requirement.get(requirement, {}).get("status") == "verified"
        ),
        "engineering_not_verified": engineering_not_verified,
        "errors": errors,
        "warnings": warnings,
        "claim_boundary": {
            "can_claim": can_claim,
            "cannot_claim": cannot_claim,
        },
    }


def _write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def _write_markdown(path: Path, payload: dict[str, Any]) -> None:
    lines = [
        "# Goal Gap Classification",
        "",
        f"Generated date: {payload['generated_date']}",
        f"Status: `{payload['status']}`",
        f"Audit overall status: `{payload['audit_overall_status']}`",
        f"Remaining work class: `{payload['remaining_work_class']}`",
        f"Open gap count: `{payload['open_gap_count']}`",
        "",
        "## Doc-Sync Open Gaps",
        "",
    ]
    lines.extend(f"- {item}" for item in payload["doc_sync_open_gaps"]) if payload["doc_sync_open_gaps"] else lines.append("- None")
    lines.extend(["", "## Unexpected Open Gaps", ""])
    lines.extend(f"- {item}" for item in payload["unexpected_open_gaps"]) if payload["unexpected_open_gaps"] else lines.append("- None")
    lines.extend(["", "## Engineering Verified Requirements", ""])
    lines.extend(f"- {item}" for item in payload["engineering_verified_requirements"])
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
    today = date.today().isoformat()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--audit", default=f"reports/goal_completion_audit_{today}.json")
    parser.add_argument("--json-out", default=f"reports/goal_gap_classification_{today}.json")
    parser.add_argument("--report-out", default=f"reports/goal_gap_classification_{today}.md")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    payload = classify(Path(args.audit))
    _write_json(Path(args.json_out), payload)
    _write_markdown(Path(args.report_out), payload)
    print(f"status: {payload['status']}")
    print(f"remaining_work_class: {payload['remaining_work_class']}")
    print(f"open_gap_count: {payload['open_gap_count']}")
    if payload["errors"]:
        print("errors:")
        for error in payload["errors"]:
            print(f"- {error}")
        raise SystemExit(1)


if __name__ == "__main__":
    main()
