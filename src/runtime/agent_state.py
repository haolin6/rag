from __future__ import annotations

from typing import Any, TypedDict

from src.runtime.types import AgentRequest, AgentResponse, RetrievalHit, RouterDecision


class AgentState(TypedDict, total=False):
    request: AgentRequest
    mode: str
    direct_domain: str | None
    router_decision: RouterDecision
    domain_id: str
    agent: Any
    tool_plan: Any
    query_rewrite_result: Any
    original_query: str
    retrieval_query: str
    query_expansions: list[str]
    retrieval_attempts: list[Any]
    query_sufficiency: Any
    history_resolution: Any
    contextualized_query: str
    rewritten_query: str
    retrieval_repair_status: str
    retrieval_repair_result: Any
    claim_grounding_result: Any
    claim_repair_result: Any
    claim_grounding_mode: str
    hits: list[RetrievalHit]
    draft_response: AgentResponse
    final_response: AgentResponse
    grounding_result: Any
    review_result: Any
    trace: list[dict[str, Any]]
