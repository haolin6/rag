from __future__ import annotations

import argparse
import csv
import json
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

from src.runtime.claim_grounding import audit_claim_grounding
from src.runtime.config_loader import REPO_ROOT


DEFAULT_CASES = REPO_ROOT / "data" / "eval" / "claim_grounding_v1.jsonl"
DEFAULT_METRICS_OUT = REPO_ROOT / "reports" / "experiments" / "claim_grounding_v1_rules_report.csv"
DEFAULT_DETAILS_OUT = REPO_ROOT / "reports" / "experiments" / "claim_grounding_v1_rules_details.jsonl"

UNSUPPORTED_STATUSES = {"unsupported", "contradicted", "not_verifiable"}
REPAIRABLE_STATUSES = {"partially_supported", "unsupported", "contradicted", "not_verifiable"}


def load_jsonl(path: Path) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    with path.open("r", encoding="utf-8") as handle:
        for line in handle:
            cleaned = line.strip()
            if cleaned:
                rows.append(json.loads(cleaned))
    return rows


def write_jsonl(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as handle:
        for row in rows:
            handle.write(json.dumps(row, ensure_ascii=False) + "\n")


def write_metrics_csv(path: Path, metrics: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(["metric", "value"])
        for key, value in metrics.items():
            if isinstance(value, float):
                writer.writerow([key, f"{value:.6f}"])
            else:
                writer.writerow([key, value])


def percentile(values: list[float], pct: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    if len(ordered) == 1:
        return ordered[0]
    index = (len(ordered) - 1) * pct
    lower = int(index)
    upper = min(lower + 1, len(ordered) - 1)
    weight = index - lower
    return ordered[lower] * (1 - weight) + ordered[upper] * weight


def _risk_level(case: dict[str, Any], expected_claim: dict[str, Any]) -> str:
    if expected_claim.get("risk_level"):
        return str(expected_claim.get("risk_level"))
    return str(case.get("risk_level", "medium"))


def _prediction_for_expected_claim(
    result: dict[str, Any],
    expected_claim: dict[str, Any],
    ordinal: int,
    *,
    claims_key: str = "claims",
    verdicts_key: str = "verdicts",
) -> tuple[dict[str, Any], dict[str, Any]]:
    claims = list(result.get(claims_key, []) or [])
    verdicts = {
        str(verdict.get("claim_id", "")): verdict
        for verdict in list(result.get(verdicts_key, []) or [])
    }
    expected_claim_id = str(expected_claim.get("claim_id", ""))
    claim = next((item for item in claims if str(item.get("claim_id", "")) == expected_claim_id), None)
    if claim is None:
        policy_claims = [item for item in claims if bool(item.get("is_policy_claim"))]
        if ordinal < len(policy_claims):
            claim = policy_claims[ordinal]
        elif ordinal < len(claims):
            claim = claims[ordinal]
        else:
            claim = {
                "claim_id": "",
                "text": "",
                "citation_markers": [],
                "is_policy_claim": False,
                "risk_level": "low",
            }
    predicted_verdict = verdicts.get(str(claim.get("claim_id", "")))
    if predicted_verdict is None:
        predicted_verdict = {
            "claim_id": claim.get("claim_id", ""),
            "support_status": "not_a_policy_claim",
            "confidence": 1.0,
            "supporting_evidence_ids": [],
            "reason": "sentence_does_not_contain_policy_claim",
            "verifier_backend": "rules",
            "latency_ms": 0.0,
        }
    return claim, predicted_verdict


def _json(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True)


def run_cases(args: argparse.Namespace, cases: list[dict[str, Any]]) -> list[dict[str, Any]]:
    details: list[dict[str, Any]] = []
    for case in cases:
        answer = str(case.get("draft_answer", ""))
        result = audit_claim_grounding(
            answer=answer,
            retrieved_context=list(case.get("retrieved_context", []) or []),
            mode=args.mode,
            verifier_backend=args.verifier_backend,
            repair_backend=args.repair_backend,
        )
        result_payload = result.to_dict()
        expected_claims = list(case.get("expected_claims", []) or [])
        if not expected_claims:
            expected_claims = [
                {
                    "claim_id": "",
                    "text": "",
                    "expected_support_status": "not_a_policy_claim",
                    "expected_evidence_ids": [],
                    "risk_level": "low",
                }
            ]
        for ordinal, expected_claim in enumerate(expected_claims):
            predicted_claim, predicted_verdict = _prediction_for_expected_claim(
                result_payload,
                expected_claim,
                ordinal,
            )
            initial_claim, initial_verdict = _prediction_for_expected_claim(
                result_payload,
                expected_claim,
                ordinal,
                claims_key="initial_claims",
                verdicts_key="initial_verdicts",
            )
            predicted = str(predicted_verdict.get("support_status", ""))
            initial_predicted = str(initial_verdict.get("support_status", ""))
            expected = str(expected_claim.get("expected_support_status", ""))
            pass_status = initial_predicted == expected
            details.append(
                {
                    "id": case["id"],
                    "claim_eval_id": f"{case['id']}::{expected_claim.get('claim_id', ordinal + 1)}",
                    "mode": args.mode,
                    "domain": case.get("domain", ""),
                    "case_category": case.get("case_category", ""),
                    "risk_level": _risk_level(case, expected_claim),
                    "expected_claim_id": expected_claim.get("claim_id", ""),
                    "expected_claim_text": expected_claim.get("text", ""),
                    "expected_evidence_ids": expected_claim.get("expected_evidence_ids", []),
                    "initial_predicted_claim_id": initial_claim.get("claim_id", ""),
                    "initial_predicted_claim_text": initial_claim.get("text", ""),
                    "initial_predicted_claim": initial_claim,
                    "initial_predicted_verdict": initial_verdict,
                    "predicted_claim_id": predicted_claim.get("claim_id", ""),
                    "predicted_claim_text": predicted_claim.get("text", ""),
                    "predicted_claim": predicted_claim,
                    "predicted_verdict": predicted_verdict,
                    "expected_support_status": expected,
                    "initial_predicted_support_status": initial_predicted,
                    "predicted_support_status": predicted,
                    "status_match": pass_status,
                    "answer_changed": result.answer_changed,
                    "strict_refusal": result.strict_refusal,
                    "draft_answer": answer,
                    "final_answer": result.final_answer,
                    "retrieved_context": case.get("retrieved_context", []),
                    "initial_claims": result_payload["initial_claims"],
                    "initial_mappings": result_payload["initial_mappings"],
                    "initial_verdicts": result_payload["initial_verdicts"],
                    "claims": result_payload["claims"],
                    "mappings": result_payload["mappings"],
                    "verdicts": result_payload["verdicts"],
                    "repair_actions": result_payload["repair_actions"],
                    "trace": result_payload["trace"],
                }
            )
    return details


def compute_metrics(cases: list[dict[str, Any]], details: list[dict[str, Any]]) -> dict[str, Any]:
    claim_denominator = len(details) or 1
    case_denominator = len(cases) or 1
    policy_claim_count = 0
    supported_count = 0
    unsupported_count = 0
    cited_policy_count = 0
    citation_entailment_count = 0
    status_match_count = 0
    false_positive_count = 0
    false_negative_count = 0
    repair_needed_count = 0
    repair_attempted_count = 0
    repair_success_count = 0
    over_refusal_count = 0
    answer_changed_by_case: dict[str, bool] = {}
    strict_refusal_by_case: dict[str, bool] = {}
    latencies: list[float] = []
    groups: dict[str, Counter[str]] = defaultdict(Counter)

    for detail in details:
        expected = str(detail["expected_support_status"])
        mode = str(detail.get("mode", "audit_only"))
        initial_predicted = str(detail.get("initial_predicted_support_status", detail["predicted_support_status"]))
        predicted = str(detail["predicted_support_status"])
        status_match = bool(detail["status_match"])
        status_match_count += int(status_match)
        answer_changed_by_case[str(detail["id"])] = bool(detail["answer_changed"])
        strict_refusal_by_case[str(detail["id"])] = bool(detail.get("strict_refusal", False))
        predicted_claim = dict(detail.get("predicted_claim", {}) or {})
        predicted_verdict = dict(detail.get("predicted_verdict", {}) or {})
        initial_verdict = dict(detail.get("initial_predicted_verdict", {}) or {})
        is_policy_eval = expected != "not_a_policy_claim" or initial_predicted != "not_a_policy_claim"
        if is_policy_eval:
            policy_claim_count += 1
            if predicted == "supported":
                supported_count += 1
            if predicted in UNSUPPORTED_STATUSES:
                unsupported_count += 1
            if predicted_claim.get("citation_markers"):
                cited_policy_count += 1
                if predicted == "supported":
                    citation_entailment_count += 1
        latencies.append(float(predicted_verdict.get("latency_ms", 0.0) or 0.0))

        if initial_predicted in REPAIRABLE_STATUSES and is_policy_eval:
            repair_needed_count += 1
            if mode in {"repair", "strict"}:
                repair_attempted_count += 1
                if predicted in {"supported", "not_a_policy_claim"}:
                    repair_success_count += 1

        if expected == "supported" and predicted == "not_a_policy_claim":
            over_refusal_count += 1

        if expected == "supported" and initial_predicted in UNSUPPORTED_STATUSES:
            false_positive_count += 1
        if expected in UNSUPPORTED_STATUSES and initial_predicted == "supported":
            false_negative_count += 1

        for prefix, value in (
            ("by_domain", detail.get("domain", "")),
            ("by_case_category", detail.get("case_category", "")),
            ("by_risk_level", detail.get("risk_level", "")),
        ):
            key = f"{prefix}.{value}"
            groups[key]["case_count"] += 1
            groups[key]["status_match_count"] += int(status_match)
            groups[key]["policy_claim_count"] += int(is_policy_eval)

    policy_denominator = policy_claim_count or 1
    cited_denominator = cited_policy_count or 1
    supported_expected = sum(1 for item in details if item["expected_support_status"] == "supported") or 1
    unsupported_expected = (
        sum(1 for item in details if item["expected_support_status"] in UNSUPPORTED_STATUSES) or 1
    )
    answer_changed_count = sum(1 for changed in answer_changed_by_case.values() if changed)
    strict_refusal_count = sum(1 for refused in strict_refusal_by_case.values() if refused)
    metrics: dict[str, Any] = {
        "case_count": len(cases),
        "claim_eval_count": len(details),
        "policy_claim_count": policy_claim_count,
        "claim_support_rate": supported_count / policy_denominator,
        "unsupported_claim_rate": unsupported_count / policy_denominator,
        "citation_presence_rate": cited_policy_count / policy_denominator,
        "citation_entailment_rate": citation_entailment_count / cited_denominator,
        "verifier_accuracy": status_match_count / claim_denominator,
        "verifier_false_positive_rate": false_positive_count / supported_expected,
        "verifier_false_negative_rate": false_negative_count / unsupported_expected,
        "avg_verifier_latency_ms": sum(latencies) / (len(latencies) or 1),
        "p95_verifier_latency_ms": percentile(latencies, 0.95),
        "repair_needed_count": repair_needed_count,
        "repair_attempted_count": repair_attempted_count,
        "repair_success_count": repair_success_count,
        "repair_success_rate": repair_success_count / (repair_attempted_count or 1),
        "strict_refusal_count": strict_refusal_count,
        "over_refusal_count": over_refusal_count,
        "over_refusal_rate": over_refusal_count / supported_expected,
        "answer_changed_count": answer_changed_count,
        "answer_changed_rate": answer_changed_count / case_denominator,
        "initial_status_counts": _json(Counter(str(item["initial_predicted_support_status"]) for item in details)),
        "status_counts": _json(Counter(str(item["predicted_support_status"]) for item in details)),
    }
    for key, counter in sorted(groups.items()):
        group_denominator = counter["case_count"] or 1
        metrics[f"{key}.case_count"] = counter["case_count"]
        metrics[f"{key}.policy_claim_count"] = counter["policy_claim_count"]
        metrics[f"{key}.verifier_accuracy"] = counter["status_match_count"] / group_denominator
        metrics[f"{key}.status_match_count"] = counter["status_match_count"]
    return metrics


def main() -> None:
    parser = argparse.ArgumentParser(description="Evaluate first-version claim-level grounding audit.")
    parser.add_argument("--cases", default=str(DEFAULT_CASES))
    parser.add_argument("--mode", default="audit_only", choices=["audit_only", "off", "repair", "strict"])
    parser.add_argument("--verifier-backend", default="rules", choices=["rules"])
    parser.add_argument("--repair-backend", default="template", choices=["template"])
    parser.add_argument("--metrics-out", default=str(DEFAULT_METRICS_OUT))
    parser.add_argument("--details-out", default=str(DEFAULT_DETAILS_OUT))
    args = parser.parse_args()

    cases = load_jsonl(Path(args.cases))
    details = run_cases(args, cases)
    metrics = compute_metrics(cases, details)
    write_jsonl(Path(args.details_out), details)
    write_metrics_csv(Path(args.metrics_out), metrics)

    print("Claim grounding evaluation finished.")
    for key in (
        "case_count",
        "policy_claim_count",
        "verifier_accuracy",
        "unsupported_claim_rate",
        "p95_verifier_latency_ms",
        "answer_changed_count",
    ):
        print(f"{key}: {metrics[key]}")


if __name__ == "__main__":
    main()
