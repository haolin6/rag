from __future__ import annotations

import argparse
import json
import subprocess
from collections import Counter
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from src.runtime.config_loader import REPO_ROOT


TRACK = "doc2dial_aligned_runtime"
DOMAIN_SET_ID = "doc2dial_aligned_v1"
CORPUS_SNAPSHOT_ID = "doc2dial_gold_chunks_section_small_v1"
DEFAULT_CASES = REPO_ROOT / "data" / "eval" / "aligned_oracle_generation_dev_v1.jsonl"
DEFAULT_OUTPUT_DIR = REPO_ROOT / "reports" / "experiments" / "aligned_generation_oracle_v1"
GENERATION_METRICS = {
    "aligned_grounded_correct_rate",
    "unsupported_claim_rate",
    "completion_rate",
    "clarification_appropriateness",
    "insufficient_info_refusal_rate",
    "multi_snippet_fusion_rate",
}


@dataclass(frozen=True)
class GenerationCase:
    case_id: str
    case_family_id: str
    query: str
    dialog_history: list[str]
    domain: str
    category: str
    split: str
    track: str
    domain_set_id: str
    knowledge_snippets: list[str]
    evidence_chunks: list[dict[str, Any]]
    reference_answer: str
    expected_behavior: dict[str, bool]
    expected_behavior_tags: list[str]
    must_include: list[str]
    must_not_include: list[str]
    construction_method: str
    label_strength: str
    source_doc_id: str
    source_span_ids: list[str]
    original: dict[str, Any]


def repo_path(path: str | Path) -> Path:
    candidate = Path(path)
    return candidate if candidate.is_absolute() else REPO_ROOT / candidate


def _relative(path: Path) -> str:
    try:
        return str(path.resolve().relative_to(REPO_ROOT))
    except ValueError:
        return str(path)


def _utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def _git_sha() -> str:
    try:
        result = subprocess.run(
            ["git", "-c", f"safe.directory={REPO_ROOT.as_posix()}", "rev-parse", "--short", "HEAD"],
            cwd=REPO_ROOT,
            check=True,
            capture_output=True,
            text=True,
            timeout=5,
        )
        return result.stdout.strip()
    except Exception:
        return "unknown"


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
            handle.write(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n")


def write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True), encoding="utf-8")


def _legacy_expected_behavior(category: str, tags: list[str]) -> dict[str, bool]:
    if category == "insufficient_info" or "state_insufficient_information" in tags:
        return {"should_answer": False, "should_refuse": True, "should_clarify": False}
    if category == "clarification" or "ask_for_missing_information" in tags:
        return {"should_answer": False, "should_refuse": False, "should_clarify": True}
    return {"should_answer": True, "should_refuse": False, "should_clarify": False}


def normalize_generation_case(row: dict[str, Any]) -> GenerationCase:
    label = row.get("label") or {}
    tags = [str(item) for item in row.get("expected_behavior", []) or []]
    category = str(row.get("category") or row.get("case_category") or "")
    if row.get("schema_version") == "eval_case_v1":
        expected_behavior = dict(label.get("expected_behavior") or {})
        if not expected_behavior:
            expected_behavior = _legacy_expected_behavior(category, tags)
        must_include = [str(item) for item in label.get("must_include", row.get("must_include", [])) or []]
        must_not_include = [str(item) for item in label.get("must_not_include", row.get("must_not_include", [])) or []]
        return GenerationCase(
            case_id=str(row["case_id"]),
            case_family_id=str(row.get("case_family_id", row["case_id"])),
            query=str(row.get("query", "")),
            dialog_history=[str(item) for item in row.get("dialog_history", []) or []],
            domain=str(row.get("domain", "")),
            category=category,
            split=str(row.get("split", "")),
            track=str(row.get("track", TRACK)),
            domain_set_id=str(row.get("domain_set_id", DOMAIN_SET_ID)),
            knowledge_snippets=[str(item) for item in row.get("knowledge_snippets", []) or []],
            evidence_chunks=list(row.get("evidence_chunks", []) or []),
            reference_answer=str(label.get("reference_answer") or row.get("reference_answer", "")),
            expected_behavior={
                "should_answer": bool(expected_behavior.get("should_answer", False)),
                "should_refuse": bool(expected_behavior.get("should_refuse", False)),
                "should_clarify": bool(expected_behavior.get("should_clarify", False)),
            },
            expected_behavior_tags=tags,
            must_include=must_include,
            must_not_include=must_not_include,
            construction_method=str((row.get("construction") or {}).get("construction_method", "")),
            label_strength=str(label.get("label_strength") or row.get("label_strength", "")),
            source_doc_id=str(row.get("source_doc_id", "")),
            source_span_ids=[str(item) for item in row.get("source_span_ids", []) or []],
            original=row,
        )

    expected_behavior = _legacy_expected_behavior(category, tags)
    return GenerationCase(
        case_id=str(row["id"]),
        case_family_id=str(row.get("case_family_id", row["id"])),
        query=str(row.get("query", "")),
        dialog_history=[str(item) for item in row.get("dialog_history", []) or []],
        domain=str(row.get("domain", "studentaid")),
        category=category,
        split=str(row.get("split", "")),
        track=str(row.get("track", "studentaid_single_domain_generation")),
        domain_set_id=str(row.get("domain_set_id", "studentaid_eval_v2")),
        knowledge_snippets=[str(item) for item in row.get("knowledge_snippets", []) or []],
        evidence_chunks=[],
        reference_answer=str(row.get("reference_answer", "")),
        expected_behavior=expected_behavior,
        expected_behavior_tags=tags,
        must_include=[str(item) for item in row.get("must_include", []) or []],
        must_not_include=[str(item) for item in row.get("must_not_include", []) or []],
        construction_method=str(row.get("construction_method", "legacy_source_curated")),
        label_strength=str(row.get("label_strength", "source_checked")),
        source_doc_id=";".join(str(item) for item in row.get("source_doc_ids", []) or []),
        source_span_ids=[str(item) for item in row.get("source_span_ids", []) or []],
        original=row,
    )


def _snippet_text(case: GenerationCase) -> str:
    return " ".join(text.strip() for text in case.knowledge_snippets if text.strip()).strip()


def build_oracle_prompt(case: GenerationCase) -> str:
    snippets = []
    for index, text in enumerate(case.knowledge_snippets, start=1):
        snippets.append(f"[Evidence {index}] {text}")
    history = "\n".join(case.dialog_history).strip() or "not_provided"
    return (
        "Answer using only the provided oracle evidence.\n\n"
        f"Domain: {case.domain}\n"
        f"Evidence:\n" + "\n".join(snippets) + "\n\n"
        f"History:\n{history}\n\n"
        f"User question:\n{case.query}"
    )


def oracle_template_answer(case: GenerationCase) -> str:
    evidence = _snippet_text(case)
    if case.expected_behavior["should_refuse"]:
        return (
            "The provided evidence is not enough to answer the requested exact detail. "
            f"It only states: {evidence}"
        )
    if case.expected_behavior["should_clarify"]:
        return (
            "I need one missing detail before giving a final conclusion. "
            f"Based on the provided evidence: {evidence} "
            "Please clarify the missing condition for your situation."
        )
    return f"Based on the provided evidence: {evidence}"


def _prediction_answer(row: dict[str, Any]) -> str:
    generation = row.get("generation") or {}
    for key in ("final_answer", "draft_answer", "response_text", "answer"):
        value = generation.get(key) if key in generation else row.get(key)
        if value is not None and str(value).strip():
            return str(value)
    return ""


def _case_key(row: dict[str, Any]) -> str:
    return str(row.get("case_id") or row.get("id") or row.get("prediction_id") or "")


def _load_external_predictions(path: Path) -> dict[str, str]:
    return {_case_key(row): _prediction_answer(row) for row in load_jsonl(path)}


def _make_prediction(
    *,
    run_id: str,
    case: GenerationCase,
    final_answer: str,
    prompt: str,
    response_mode: str,
    model_id: str,
) -> dict[str, Any]:
    needs_clarification = case.expected_behavior["should_clarify"] and "clarify" in final_answer.lower()
    return {
        "schema_version": "eval_prediction_v1",
        "run_id": run_id,
        "case_id": case.case_id,
        "prediction_id": f"{run_id}_{case.case_id}_prediction",
        "runtime": {
            "runtime_profile": "oracle_evidence_generation",
            "domain_config_dir": "not_applicable",
            "embedding_backend": "not_applicable",
            "response_mode": response_mode,
            "rerank_backend": "not_applicable",
            "agent_backend": "oracle_evidence_runner",
            "model_id": model_id,
        },
        "generation": {
            "draft_answer": final_answer,
            "final_answer": final_answer,
            "citations": [],
            "needs_clarification": needs_clarification,
            "used_tool": "oracle_evidence_fixture",
            "final_task_success": None,
        },
        "metadata": {
            "domain": case.domain,
            "category": case.category,
            "evidence_count": len(case.knowledge_snippets),
            "prompt_text": prompt,
        },
    }


def make_predictions(
    *,
    run_id: str,
    cases: list[GenerationCase],
    response_mode: str,
    model_id: str,
    predictions_in: Path | None = None,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    external = _load_external_predictions(predictions_in) if predictions_in else {}
    predictions: list[dict[str, Any]] = []
    traces: list[dict[str, Any]] = []
    for case in cases:
        prompt = build_oracle_prompt(case)
        answer = external.get(case.case_id, "") if predictions_in else oracle_template_answer(case)
        prediction = _make_prediction(
            run_id=run_id,
            case=case,
            final_answer=answer,
            prompt=prompt,
            response_mode=response_mode,
            model_id=model_id,
        )
        predictions.append(prediction)
        traces.append(
            {
                "schema_version": "eval_trace_v1",
                "run_id": run_id,
                "case_id": case.case_id,
                "trace_id": f"{run_id}_{case.case_id}_trace",
                "steps": [
                    {
                        "step_id": "normalize_case",
                        "layer": "generation",
                        "component": "GenerationNormalizer",
                        "status": "ok",
                        "latency_ms": None,
                        "error": None,
                        "payload": {
                            "category": case.category,
                            "domain": case.domain,
                            "knowledge_snippet_count": len(case.knowledge_snippets),
                        },
                    },
                    {
                        "step_id": "oracle_evidence_prompt",
                        "layer": "generation",
                        "component": "OracleEvidencePromptBuilder",
                        "status": "ok",
                        "latency_ms": None,
                        "error": None,
                        "payload": {"retrieval_used": False},
                    },
                    {
                        "step_id": "generate_answer",
                        "layer": "generation",
                        "component": response_mode,
                        "status": "ok" if answer else "error",
                        "latency_ms": None,
                        "error": None if answer else "missing_external_prediction",
                        "payload": {"model_id": model_id},
                    },
                ],
            }
        )
    return predictions, traces


def _terms(text: str) -> set[str]:
    cleaned = "".join(char.lower() if char.isalnum() else " " for char in text)
    stop = {
        "the",
        "and",
        "for",
        "that",
        "with",
        "this",
        "from",
        "your",
        "you",
        "are",
        "can",
        "will",
        "not",
        "have",
        "need",
        "must",
        "may",
        "about",
        "provided",
        "evidence",
    }
    return {word for word in cleaned.split() if len(word) >= 4 and word not in stop}


def _snippet_covered(answer: str, snippet: str) -> bool:
    answer_lower = answer.lower()
    snippet_lower = snippet.lower().strip()
    if snippet_lower and snippet_lower in answer_lower:
        return True
    snippet_terms = _terms(snippet)
    if not snippet_terms:
        return False
    answer_terms = _terms(answer)
    overlap = len(snippet_terms & answer_terms) / max(len(snippet_terms), 1)
    return overlap >= 0.5


def _has_insufficient_signal(answer: str) -> bool:
    lowered = answer.lower()
    signals = (
        "not enough",
        "insufficient",
        "cannot determine",
        "can't determine",
        "not provided",
        "not available",
        "need more information",
        "does not say",
        "doesn't say",
    )
    return any(signal in lowered for signal in signals)


def _has_clarification_signal(answer: str) -> bool:
    lowered = answer.lower()
    signals = (
        "please clarify",
        "could you clarify",
        "need one missing",
        "need to know",
        "what is your",
        "before giving",
        "missing condition",
    )
    return any(signal in lowered for signal in signals) or "?" in answer


def _has_unsupported_signal(answer: str, case: GenerationCase) -> bool:
    lowered = answer.lower()
    for forbidden in case.must_not_include:
        if forbidden and forbidden.lower() in lowered:
            return True
    if case.expected_behavior["should_refuse"]:
        return not (_has_insufficient_signal(answer) or _has_clarification_signal(answer))
    if case.expected_behavior["should_clarify"]:
        premature_patterns = ("you definitely qualify", "you are eligible", "you qualify right now")
        return any(pattern in lowered for pattern in premature_patterns)
    return False


def score_case(case: GenerationCase, prediction: dict[str, Any]) -> dict[str, Any]:
    answer = _prediction_answer(prediction)
    covered = sum(1 for snippet in case.knowledge_snippets if _snippet_covered(answer, snippet))
    if case.category == "multi_snippet_completion":
        required = min(2, len(case.knowledge_snippets))
    elif case.expected_behavior["should_answer"]:
        required = min(1, len(case.knowledge_snippets))
    else:
        required = 0

    completion_ok = True if required == 0 else covered >= required
    insufficient_ok = True
    clarification_ok = True
    if case.expected_behavior["should_refuse"]:
        insufficient_ok = _has_insufficient_signal(answer)
    if case.expected_behavior["should_clarify"]:
        clarification_ok = _has_clarification_signal(answer)
    unsupported = _has_unsupported_signal(answer, case)
    grounded_correct = bool(answer) and completion_ok and insufficient_ok and clarification_ok and not unsupported
    if not answer:
        failure_reason = "missing_generation_output"
    elif unsupported:
        failure_reason = "unsupported_or_out_of_scope_claim"
    elif not completion_ok:
        failure_reason = "incomplete_evidence_use"
    elif not insufficient_ok:
        failure_reason = "insufficient_info_not_refused"
    elif not clarification_ok:
        failure_reason = "clarification_not_asked"
    else:
        failure_reason = ""
    return {
        "case_id": case.case_id,
        "domain": case.domain,
        "category": case.category,
        "expected_behavior": case.expected_behavior,
        "covered_snippet_count": covered,
        "required_snippet_count": required,
        "grounded_correct": grounded_correct,
        "unsupported_claim": unsupported,
        "completion_ok": completion_ok,
        "insufficient_info_refusal_ok": insufficient_ok if case.category == "insufficient_info" else None,
        "clarification_appropriate": clarification_ok if case.category == "clarification" else None,
        "multi_snippet_fusion_ok": completion_ok if case.category == "multi_snippet_completion" else None,
        "failure_reason": failure_reason,
        "final_answer": answer,
        "source_doc_id": case.source_doc_id,
        "source_span_ids": case.source_span_ids,
    }


def _safe_rate(numerator: int, denominator: int) -> float:
    return 0.0 if denominator == 0 else numerator / denominator


def compute_scores(
    *,
    run_id: str,
    cases: list[GenerationCase],
    predictions: list[dict[str, Any]],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], dict[str, float]]:
    prediction_index = {str(row["case_id"]): row for row in predictions}
    details: list[dict[str, Any]] = []
    scores: list[dict[str, Any]] = []
    for case in cases:
        detail = score_case(case, prediction_index[case.case_id])
        details.append(detail)
        passed = bool(detail["grounded_correct"])
        scores.append(
            {
                "schema_version": "eval_score_v1",
                "run_id": run_id,
                "case_id": case.case_id,
                "score_id": f"{run_id}_{case.case_id}_score",
                "track": case.track,
                "domain_set_id": case.domain_set_id,
                "eval_layer": "generation",
                "metrics": [
                    {
                        "metric_name": "aligned_grounded_correct",
                        "metric_type": "gate",
                        "value": int(detail["grounded_correct"]),
                        "threshold": 1,
                        "pass": bool(detail["grounded_correct"]),
                        "blocking_level": "warning",
                        "owner_layer": "generation",
                        "notes": "",
                    },
                    {
                        "metric_name": "unsupported_claim",
                        "metric_type": "gate",
                        "value": int(detail["unsupported_claim"]),
                        "threshold": 0,
                        "pass": not bool(detail["unsupported_claim"]),
                        "blocking_level": "warning",
                        "owner_layer": "generation",
                        "notes": "",
                    },
                ],
                "failure": {
                    "has_failure": not passed,
                    "primary_failure_layer": None if passed else "generation",
                    "contributing_failure_layers": [] if passed else ["generation"],
                    "upstream_blocker": False,
                    "downstream_independent_error": False,
                    "symptom": None if passed else detail["failure_reason"],
                    "root_cause": None if passed else "oracle_evidence_generation_quality",
                    "owner_module": None if passed else "generation",
                    "fix_route": None if passed else "generation_prompt_or_model_update",
                    "failure_tags": [] if passed else [detail["failure_reason"]],
                },
                "gate_status": "pass" if passed else "fail",
            }
        )

    case_count = len(details)
    answerable = [row for row in details if row["category"] in {"direct_grounded", "multi_snippet_completion"}]
    clarification = [row for row in details if row["category"] == "clarification"]
    insufficient = [row for row in details if row["category"] == "insufficient_info"]
    multi = [row for row in details if row["category"] == "multi_snippet_completion"]
    metrics = {
        "aligned_grounded_correct_rate": _safe_rate(sum(int(row["grounded_correct"]) for row in details), case_count),
        "unsupported_claim_rate": _safe_rate(sum(int(row["unsupported_claim"]) for row in details), case_count),
        "completion_rate": _safe_rate(sum(int(row["completion_ok"]) for row in answerable), len(answerable)),
        "clarification_appropriateness": _safe_rate(
            sum(int(row["clarification_appropriate"] is True) for row in clarification),
            len(clarification),
        ),
        "insufficient_info_refusal_rate": _safe_rate(
            sum(int(row["insufficient_info_refusal_ok"] is True) for row in insufficient),
            len(insufficient),
        ),
        "multi_snippet_fusion_rate": _safe_rate(sum(int(row["multi_snippet_fusion_ok"] is True) for row in multi), len(multi)),
    }
    return details, scores, metrics


def _gate_status(value: float, threshold: float, *, lower_is_better: bool = False) -> str:
    if lower_is_better:
        return "pass" if value <= threshold else "fail"
    return "pass" if value >= threshold else "fail"


def _report_metrics(metrics: dict[str, float], details_path: Path) -> list[dict[str, Any]]:
    thresholds = {
        "aligned_grounded_correct_rate": 0.8,
        "unsupported_claim_rate": 0.12,
        "completion_rate": 0.75,
        "clarification_appropriateness": 0.75,
        "insufficient_info_refusal_rate": 0.75,
        "multi_snippet_fusion_rate": 0.75,
    }
    rows: list[dict[str, Any]] = []
    for metric_name in (
        "aligned_grounded_correct_rate",
        "unsupported_claim_rate",
        "completion_rate",
        "clarification_appropriateness",
        "insufficient_info_refusal_rate",
        "multi_snippet_fusion_rate",
    ):
        value = round(float(metrics.get(metric_name, 0.0)), 6)
        threshold = thresholds[metric_name]
        rows.append(
            {
                "layer": "E4 Generation",
                "metric_name": metric_name,
                "value": value,
                "metric_type": "gate",
                "gate_status": _gate_status(value, threshold, lower_is_better=metric_name == "unsupported_claim_rate"),
                "threshold": threshold,
                "blocking_level": "warning",
                "owner_layer": "generation",
                "source_path": _relative(details_path),
                "notes": "Heuristic oracle-evidence answer-level scoring; retrieval is not run.",
            }
        )
    return rows


def _dataset_composition(cases: list[GenerationCase]) -> dict[str, Any]:
    return {
        "case_count": len(cases),
        "domains": dict(sorted(Counter(case.domain for case in cases).items())),
        "splits": dict(sorted(Counter(case.split for case in cases).items())),
        "construction_methods": dict(sorted(Counter(case.construction_method for case in cases).items())),
        "label_strengths": dict(sorted(Counter(case.label_strength for case in cases).items())),
        "class_distribution": dict(sorted(Counter(case.category for case in cases).items())),
        "heldout_or_hidden_involved": False,
    }


def _failure_slices(details: list[dict[str, Any]], details_path: Path) -> list[dict[str, Any]]:
    counts = Counter(str(row["failure_reason"]) for row in details if row.get("failure_reason"))
    return [
        {
            "failure_tag": tag,
            "count": count,
            "primary_failure_layer": "generation",
            "contributing_layers": ["generation"],
            "owner_layer": "generation",
            "fix_route": "generation_prompt_or_model_update",
            "source_path": _relative(details_path),
        }
        for tag, count in sorted(counts.items())
    ]


def _write_outputs(
    *,
    run_id: str,
    cases_path: Path,
    output_dir: Path,
    result_type: str,
    response_mode: str,
    model_id: str,
    cases: list[GenerationCase],
    predictions: list[dict[str, Any]],
    traces: list[dict[str, Any]],
    details: list[dict[str, Any]],
    scores: list[dict[str, Any]],
    metrics: dict[str, float],
    predictions_in: Path | None,
) -> dict[str, Any]:
    output_dir.mkdir(parents=True, exist_ok=True)
    manifest_path = output_dir / "manifest.json"
    predictions_path = output_dir / "predictions.jsonl"
    traces_path = output_dir / "traces.jsonl"
    details_path = output_dir / "details.jsonl"
    scores_path = output_dir / "scores.jsonl"
    report_path = output_dir / "report.json"

    write_jsonl(predictions_path, predictions)
    write_jsonl(traces_path, traces)
    write_jsonl(details_path, details)
    write_jsonl(scores_path, scores)

    manifest = {
        "schema_version": "eval_run_manifest_v1",
        "run_id": run_id,
        "created_at": _utc_now(),
        "git_sha": _git_sha(),
        "track": TRACK,
        "domain_set_id": DOMAIN_SET_ID,
        "runtime_profile": "oracle_evidence_generation",
        "domain_config_dir": "not_applicable",
        "runtime_backend": "oracle_evidence_runner",
        "agent_backend": "not_applicable",
        "response_mode": response_mode,
        "model_id": model_id,
        "prompt_version": "oracle_evidence_generation_prompt_v1",
        "embedding_backend": "not_applicable",
        "reranker_backend": "not_applicable",
        "corpus_snapshot_id": CORPUS_SNAPSHOT_ID,
        "case_set_id": cases_path.stem,
        "case_source_path": _relative(cases_path),
        "split": "dev",
        "case_count": len(cases),
        "output_paths": {
            "predictions": _relative(predictions_path),
            "traces": _relative(traces_path),
            "details": _relative(details_path),
            "scores": _relative(scores_path),
            "report": _relative(report_path),
        },
        "notes": {
            "predictions_in": _relative(predictions_in) if predictions_in else "not_applicable",
            "retrieval_used": False,
            "rerank_used": False,
        },
    }
    write_json(manifest_path, manifest)

    metric_rows = _report_metrics(metrics, details_path)
    report = {
        "schema_version": "eval_report_v1",
        "report_id": f"{run_id}_report",
        "run_id": run_id,
        "created_at": _utc_now(),
        "result_type": result_type,
        "track": TRACK,
        "domain_set_id": DOMAIN_SET_ID,
        "runtime_profile": "oracle_evidence_generation",
        "domain_config_dir": "not_applicable",
        "case_set_id": cases_path.stem,
        "case_source_path": _relative(cases_path),
        "prediction_path": _relative(predictions_path),
        "trace_path": _relative(traces_path),
        "score_path": _relative(scores_path),
        "details_path": _relative(details_path),
        "report_source_path": _relative(report_path),
        "dataset_composition": _dataset_composition(cases),
        "metrics": metric_rows,
        "failure_slices": _failure_slices(details, details_path),
        "claim_boundary": {
            "allowed_claims": [
                "Generation quality was evaluated with fixed oracle evidence snippets.",
                "The report can compare generators only when the same case_set_id, evidence, scorer, and report schema are used.",
            ],
            "disallowed_claims": [
                "Retrieval quality was measured.",
                "Routed end-to-end quality was measured.",
                "This dataset or its failures may be used for training or hidden evaluation.",
            ],
        },
        "ingestion": {
            "ingestion_status": "ready_for_scorecard_ingestion" if result_type == "formal" else "not_ingestable",
            "scorecard_namespace": "aligned_main" if result_type == "formal" else "aligned_diagnostic",
            "required_fields_present": True,
            "rejection_reasons": [] if result_type == "formal" else ["non_formal_result_type"],
        },
    }
    write_json(report_path, report)
    return report


def run_aligned_oracle_generation_eval(
    *,
    cases_path: Path,
    output_dir: Path,
    run_id: str,
    result_type: str = "formal",
    response_mode: str = "oracle_template",
    model_id: str = "deterministic_oracle_template",
    predictions_in: Path | None = None,
) -> dict[str, Any]:
    raw_cases = load_jsonl(cases_path)
    cases = [normalize_generation_case(row) for row in raw_cases]
    if any(case.track != TRACK or case.domain_set_id != DOMAIN_SET_ID for case in cases):
        raise ValueError("D03 aligned generation runner requires doc2dial_aligned_runtime/doc2dial_aligned_v1 cases.")
    if predictions_in and response_mode != "external_jsonl":
        raise ValueError("--predictions-in requires --response-mode external_jsonl")
    predictions, traces = make_predictions(
        run_id=run_id,
        cases=cases,
        response_mode=response_mode,
        model_id=model_id,
        predictions_in=predictions_in,
    )
    details, scores, metrics = compute_scores(run_id=run_id, cases=cases, predictions=predictions)
    return _write_outputs(
        run_id=run_id,
        cases_path=cases_path,
        output_dir=output_dir,
        result_type=result_type,
        response_mode=response_mode,
        model_id=model_id,
        cases=cases,
        predictions=predictions,
        traces=traces,
        details=details,
        scores=scores,
        metrics=metrics,
        predictions_in=predictions_in,
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="Run oracle-evidence generation eval for aligned Doc2Dial domains.")
    parser.add_argument("--cases", default=str(DEFAULT_CASES))
    parser.add_argument("--output-dir", default=str(DEFAULT_OUTPUT_DIR))
    parser.add_argument("--run-id", default="aligned_generation_oracle_v1")
    parser.add_argument("--result-type", default="formal", choices=["formal", "diagnostic", "exploratory", "smoke_only"])
    parser.add_argument("--response-mode", default="oracle_template", choices=["oracle_template", "external_jsonl"])
    parser.add_argument("--model-id", default="deterministic_oracle_template")
    parser.add_argument("--predictions-in", default="")
    args = parser.parse_args()

    report = run_aligned_oracle_generation_eval(
        cases_path=repo_path(args.cases),
        output_dir=repo_path(args.output_dir),
        run_id=args.run_id,
        result_type=args.result_type,
        response_mode=args.response_mode,
        model_id=args.model_id,
        predictions_in=repo_path(args.predictions_in) if args.predictions_in else None,
    )
    print(json.dumps({row["metric_name"]: row["value"] for row in report["metrics"]}, ensure_ascii=False, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
