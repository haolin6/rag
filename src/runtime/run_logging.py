from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


def _utc_timestamp() -> str:
    return datetime.now(timezone.utc).isoformat()


def _latest_stage(trace: list[dict[str, Any]], *names: str) -> dict[str, Any]:
    for item in reversed(trace):
        if item.get("stage") in names:
            return item
    return {}


def _score_distribution(hits: list[dict[str, Any]]) -> dict[str, Any]:
    scores = [float(hit.get("score", 0.0) or 0.0) for hit in hits]
    raw_scores = [float(hit.get("raw_score", hit.get("score", 0.0)) or 0.0) for hit in hits]
    return {
        "top_score": scores[0] if scores else None,
        "top_raw_score": raw_scores[0] if raw_scores else None,
        "scores": scores,
        "raw_scores": raw_scores,
    }


def build_structured_run_log(
    *,
    runtime_config: dict[str, Any],
    domain_config: dict[str, Any],
    original_query: str,
    result: dict[str, Any],
    run_id: str | None = None,
) -> dict[str, Any]:
    response = result.get("response") or result.get("final_response") or {}
    if "final_response" in result and isinstance(result["final_response"], dict):
        response = result["final_response"]
    if "draft_response" in result and "review_verdict" in result:
        response = result.get("final_response", response)
    trace = list(response.get("debug_trace", []) or [])
    query_rewrite = _latest_stage(trace, "query_rewrite", "prepare_retrieval")
    retrieval = _latest_stage(trace, "retrieve", "retrieval")
    no_evidence = _latest_stage(trace, "no_evidence_refusal")
    grounding = _latest_stage(trace, "grounding_verify", "grounding_refusal")
    review = _latest_stage(trace, "review", "review_skipped")
    top_hits = list(retrieval.get("top_hits", []) or [])
    citations = list(response.get("citations", []) or [])
    return {
        "run_id": run_id or str(uuid.uuid4()),
        "timestamp": _utc_timestamp(),
        "runtime_config": runtime_config,
        "domain_config": domain_config,
        "original_query": original_query,
        "rewritten_query": query_rewrite.get("rewritten_query")
        or query_rewrite.get("retrieval_query")
        or original_query,
        "query_rewrite_backend": query_rewrite.get("rewrite_backend", runtime_config.get("query_rewrite_backend", "")),
        "query_expansions": query_rewrite.get("expansion_rules")
        or query_rewrite.get("query_expansions")
        or [],
        "retrieval_backend": retrieval.get("backend", runtime_config.get("embedding_backend", "")),
        "retrieval_top_k": domain_config.get("retrieval_top_k", ""),
        "raw_retrieval_hits": top_hits,
        "rerank_backend": runtime_config.get("rerank_backend", ""),
        "reranked_hits": top_hits,
        "score_distribution": retrieval.get("score_distribution") or _score_distribution(top_hits),
        "no_evidence_decision": no_evidence or {
            "stage": "no_evidence_gate",
            "passed": bool(citations),
        },
        "draft_answer": result.get("draft_response", {}).get("answer", response.get("answer", "")),
        "citations": citations,
        "grounding_result": grounding,
        "review_result": result.get("review_verdict", review),
        "final_answer": response.get("answer", ""),
        "trace": trace,
    }


def write_run_log(
    payload: dict[str, Any],
    *,
    log_dir: Path,
    prefix: str = "chat",
) -> Path:
    log_dir.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    path = log_dir / f"{prefix}_{timestamp}.json"
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    return path
