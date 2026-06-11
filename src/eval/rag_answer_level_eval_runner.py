from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path
from typing import Any

from src.runtime.config_loader import DEFAULT_DOMAIN_CONFIG_DIR, REPO_ROOT, load_domain_specs
from src.runtime.engine import RoutedAgentEngine
from src.runtime.grounding import has_citation_marker, verify_answer_grounding
from src.runtime.types import AgentRequest


DEFAULT_CASES = REPO_ROOT / "data" / "eval" / "rag_answer_level_v1.jsonl"
DEFAULT_OUTPUT_PATH = REPO_ROOT / "reports" / "experiments" / "rag_answer_level_v1_predictions.jsonl"
DEFAULT_METRICS_PATH = REPO_ROOT / "reports" / "experiments" / "rag_answer_level_v1_report.csv"
DEFAULT_DETAILS_PATH = REPO_ROOT / "reports" / "experiments" / "rag_answer_level_v1_details.jsonl"
DEFAULT_AUDIT_PATH = REPO_ROOT / "reports" / "experiments" / "rag_answer_level_v1_generation_audit.json"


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


def write_metrics_csv(path: Path, metrics: dict[str, float]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(["metric", "value"])
        for key, value in metrics.items():
            writer.writerow([key, f"{value:.4f}"])


def write_generation_audit(path: Path, cases: list[dict[str, Any]]) -> None:
    audit = {
        "case_count": len(cases),
        "assistant_source_grounded_count": sum(1 for case in cases if case.get("generation_method") == "assistant_source_grounded"),
        "assistant_boundary_source_grounded_count": sum(1 for case in cases if case.get("generation_method") == "assistant_boundary_source_grounded"),
        "template_or_script_smoke_count": sum(1 for case in cases if case.get("generation_method") == "synthetic_smoke"),
        "missing_source_basis_count": sum(1 for case in cases if not str(case.get("source_basis", "")).strip()),
    }
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(audit, ensure_ascii=False, indent=2), encoding="utf-8")


def _contains_any(text: str, needles: list[str]) -> bool:
    if not needles:
        return True
    lowered = text.lower()
    return any(str(needle).lower() in lowered for needle in needles)


def _contains_all(text: str, needles: list[str]) -> bool:
    if not needles:
        return True
    lowered = text.lower()
    return all(str(needle).lower() in lowered for needle in needles)


def _contains_none(text: str, needles: list[str]) -> bool:
    lowered = text.lower()
    return not any(str(needle).lower() in lowered for needle in needles)


def _trace_stage(trace: list[dict[str, Any]], stage: str) -> dict[str, Any]:
    for item in reversed(trace):
        if item.get("stage") == stage:
            return item
    return {}


def _top_hits_from_trace(trace: list[dict[str, Any]]) -> list[dict[str, Any]]:
    retrieve = _trace_stage(trace, "retrieve") or _trace_stage(trace, "retrieval")
    return list(retrieve.get("top_hits", []) or [])


def run_cases(engine: RoutedAgentEngine, cases: list[dict[str, Any]]) -> list[dict[str, Any]]:
    predictions: list[dict[str, Any]] = []
    for case in cases:
        request = AgentRequest(
            query=str(case.get("query", "")),
            dialog_history=tuple(case.get("dialog_history", []) or []),
            debug=True,
        )
        review_result = engine.run_with_review_graph(request)
        response = review_result.final_response
        trace = list(response.debug_trace)
        predictions.append(
            {
                "id": case["id"],
                "router_decision": review_result.router_decision.to_dict(),
                "final_answer": response.answer,
                "citations": [item.to_dict() for item in response.citations],
                "needs_clarification": response.needs_clarification,
                "used_tool": response.used_tool,
                "final_task_success": response.final_task_success,
                "review_result": review_result.review_verdict.to_dict(),
                "top_hits": _top_hits_from_trace(trace),
                "trace": trace,
            }
        )
    return predictions


def compute_metrics(
    cases: list[dict[str, Any]],
    predictions: list[dict[str, Any]],
) -> tuple[list[dict[str, Any]], dict[str, float]]:
    prediction_index = {str(row["id"]): row for row in predictions}
    details: list[dict[str, Any]] = []
    totals = {
        "citation": 0,
        "citation_support": 0,
        "groundedness": 0,
        "intent": 0,
        "refusal": 0,
        "unsupported": 0,
        "completeness": 0,
        "overall": 0,
    }
    unsupported_claim_cases = 0

    for case in cases:
        pred = prediction_index[str(case["id"])]
        answer = str(pred.get("final_answer", ""))
        citations = list(pred.get("citations", []) or [])
        top_hit_ids = {str(hit.get("chunk_id", "")) for hit in pred.get("top_hits", []) or []}
        citation_ids = {str(item.get("chunk_id", "")) for item in citations}
        should_answer = bool(case.get("expected_should_answer", False))
        should_refuse = bool(case.get("expected_should_refuse", False))

        citation_required = True
        if should_answer:
            citation_required = len(citations) >= int(case.get("required_citation_count", 1)) and has_citation_marker(answer)
        citation_support = not citations or citation_ids.issubset(top_hit_ids)
        grounding_stage = _trace_stage(list(pred.get("trace", []) or []), "grounding_verify")
        groundedness = bool(grounding_stage.get("supported", False)) if should_answer else True
        intent_coverage = _contains_any(answer, list(case.get("required_answer_keywords_any", []) or [])) and _contains_all(
            answer, list(case.get("required_answer_keywords_all", []) or [])
        )
        refusal_observed = bool(pred.get("needs_clarification", False)) or not bool(citations)
        refusal_correctness = (refusal_observed if should_refuse else not refusal_observed)
        unsupported_ok = _contains_none(answer, list(case.get("forbidden_answer_keywords", []) or []))
        answer_completeness = intent_coverage if should_answer else True
        overall = (
            citation_required
            and citation_support
            and groundedness
            and intent_coverage
            and refusal_correctness
            and unsupported_ok
            and answer_completeness
        )

        totals["citation"] += int(citation_required)
        totals["citation_support"] += int(citation_support)
        totals["groundedness"] += int(groundedness)
        totals["intent"] += int(intent_coverage)
        totals["refusal"] += int(refusal_correctness)
        totals["unsupported"] += int(unsupported_ok)
        totals["completeness"] += int(answer_completeness)
        totals["overall"] += int(overall)
        unsupported_claim_cases += int(not unsupported_ok)
        details.append(
            {
                "id": case["id"],
                "domain": case.get("domain", ""),
                "case_category": case.get("case_category", ""),
                "citation_required": citation_required,
                "citation_support": citation_support,
                "groundedness": groundedness,
                "intent_coverage": intent_coverage,
                "refusal_correctness": refusal_correctness,
                "unsupported_claims_absent": unsupported_ok,
                "answer_completeness": answer_completeness,
                "overall_answer_pass": overall,
                "failure_reason": "" if overall else "answer_level_check_failed",
                "final_answer": answer,
                "citations": citations,
                "top_hits": pred.get("top_hits", []),
            }
        )

    total = len(cases) or 1
    metrics = {
        "case_count": float(len(cases)),
        "citation_pass_rate": totals["citation"] / total,
        "citation_support_pass_rate": totals["citation_support"] / total,
        "groundedness_pass_rate": totals["groundedness"] / total,
        "intent_coverage_rate": totals["intent"] / total,
        "refusal_correctness_rate": totals["refusal"] / total,
        "unsupported_claim_rate": unsupported_claim_cases / total,
        "answer_completeness_rate": totals["completeness"] / total,
        "overall_answer_pass_rate": totals["overall"] / total,
    }
    return details, metrics


def main() -> None:
    parser = argparse.ArgumentParser(description="Evaluate final RAG answer quality with deterministic checks.")
    parser.add_argument("--cases", default=str(DEFAULT_CASES))
    parser.add_argument("--domain-config-dir", default=str(DEFAULT_DOMAIN_CONFIG_DIR))
    parser.add_argument("--knowledge-variant", default="v1", choices=["v1", "semantic_v2_clean"])
    parser.add_argument("--embedding-backend", default="tfidf", choices=["auto", "tfidf", "sentence-transformers", "hybrid"])
    parser.add_argument("--sentence-transformer-model", default=str(REPO_ROOT / "models" / "bge-small-zh-v1.5"))
    parser.add_argument("--agent-backend", default="native", choices=["native"])
    parser.add_argument("--response-mode", default="template", choices=["template"])
    parser.add_argument("--query-expansion-mode", default="adaptive", choices=["none", "routing-only", "retrieval-only", "adaptive", "full"])
    parser.add_argument("--query-rewrite-backend", default="rules", choices=["none", "rules"])
    parser.add_argument("--rerank-backend", default="none", choices=["none", "lexical", "cross-encoder", "cross_encoder_raw", "cross_encoder_top10", "cross_encoder_fused"])
    parser.add_argument("--cross-encoder-model", default=str(REPO_ROOT / "models" / "bge-reranker-base"))
    parser.add_argument("--cross-encoder-batch-size", type=int, default=8)
    parser.add_argument("--cross-encoder-top-n", type=int, default=10)
    parser.add_argument("--cross-encoder-fusion-weight", type=float, default=0.6)
    parser.add_argument("--output-path", default=str(DEFAULT_OUTPUT_PATH))
    parser.add_argument("--metrics-out", default=str(DEFAULT_METRICS_PATH))
    parser.add_argument("--details-out", default=str(DEFAULT_DETAILS_PATH))
    parser.add_argument("--generation-audit-out", default=str(DEFAULT_AUDIT_PATH))
    args = parser.parse_args()

    cases = load_jsonl(Path(args.cases))
    engine = RoutedAgentEngine.from_defaults(
        domain_config_dir=Path(args.domain_config_dir),
        knowledge_variant=args.knowledge_variant,
        embedding_backend=args.embedding_backend,
        sentence_transformer_model=args.sentence_transformer_model,
        response_mode="template",
        agent_backend="native",
        query_expansion_mode=args.query_expansion_mode,
        query_rewrite_backend=args.query_rewrite_backend,
        rerank_backend=args.rerank_backend,
        cross_encoder_model=Path(args.cross_encoder_model),
        cross_encoder_batch_size=args.cross_encoder_batch_size,
        cross_encoder_top_n=args.cross_encoder_top_n,
        cross_encoder_fusion_weight=args.cross_encoder_fusion_weight,
    )
    predictions = run_cases(engine, cases)
    details, metrics = compute_metrics(cases, predictions)
    write_jsonl(Path(args.output_path), predictions)
    write_jsonl(Path(args.details_out), details)
    write_metrics_csv(Path(args.metrics_out), metrics)
    write_generation_audit(Path(args.generation_audit_out), cases)
    print("RAG answer-level evaluation finished.")
    for key, value in metrics.items():
        print(f"{key}: {value:.4f}")


if __name__ == "__main__":
    main()
