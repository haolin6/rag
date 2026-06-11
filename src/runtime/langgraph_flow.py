from __future__ import annotations

from dataclasses import replace
from typing import TYPE_CHECKING, Any

from langgraph.graph import END, StateGraph

from src.runtime.agent_state import AgentState
from src.runtime.grounding import ensure_citation_markers, verify_answer_grounding
from src.runtime.retrieval_repair import run_retrieval_repair
from src.runtime.types import AgentRequest, AgentResponse, RouterDecision

if TYPE_CHECKING:
    from src.runtime.engine import RoutedAgentEngine


STATUS_TOOLS = {"query_application_status", "query_loan_servicer_status"}
BOUNDARY_TOOLS = {"no_tool", "handoff_human_support", *STATUS_TOOLS}


def _append_trace(
    state: AgentState,
    stage: str,
    **payload: Any,
) -> list[dict[str, Any]]:
    return [*state.get("trace", []), {"stage": stage, **payload}]


def _response_with_trace(response: AgentResponse, state: AgentState) -> AgentResponse:
    return replace(response, debug_trace=tuple(state.get("trace", [])))


def _make_no_evidence_response(state: AgentState) -> AgentResponse:
    agent = state["agent"]
    spec = agent.spec
    answer = (
        f"我已经把问题分到 {spec.display_name}，但当前知识库没有检索到足够可靠的引用来源，"
        "所以不能给出政策结论。请补充更具体的项目名称、日期、身份条件或原始页面。"
    )
    return AgentResponse(
        domain=spec.domain_id,
        answer=answer,
        citations=(),
        needs_clarification=True,
        used_tool="retrieve_knowledge",
        debug_trace=(),
        final_task_success=False,
    )


def _make_grounding_refusal(state: AgentState) -> AgentResponse:
    draft = state["draft_response"]
    hits = state.get("hits", [])
    answer = (
        "我检索到了相关来源，但草稿答案没有被引用文档稳定支持，所以不能给出政策结论。"
        "请补充更具体的政策页面、日期或身份条件后再回答。"
    )
    answer = ensure_citation_markers(answer, hits)
    return replace(
        draft,
        answer=answer,
        needs_clarification=True,
        used_tool="grounding_refusal",
        final_task_success=False,
    )


def build_routed_agent_graph(engine: "RoutedAgentEngine", *, review_loop: bool = False):
    def route_node(state: AgentState) -> AgentState:
        request = state["request"]
        mode = state.get("mode", "routed")
        if mode == "direct":
            direct_domain = state.get("direct_domain")
            if not direct_domain:
                raise ValueError("direct mode requires --domain")
            decision = RouterDecision(
                domain=direct_domain,
                confidence=1.0,
                reason="direct domain override",
                top2_domains=(direct_domain,),
                raw_scores={direct_domain: 1.0},
            )
        else:
            decision = engine.route(request)
        return {
            "router_decision": decision,
            "domain_id": decision.domain,
            "trace": _append_trace(
                state,
                "route",
                router_decision=decision.to_dict(),
            ),
        }

    def route_condition(state: AgentState) -> str:
        decision = state["router_decision"]
        if not decision.domain or decision.confidence < engine.router_confidence_threshold:
            return "fallback"
        return "select_agent"

    def fallback_node(state: AgentState) -> AgentState:
        response = engine.fallback_agent.respond(state["request"], state["router_decision"])
        trace = _append_trace(
            state,
            "fallback",
            reason="low_confidence_or_no_domain",
            used_tool=response.used_tool,
        )
        return {"draft_response": response, "trace": trace}

    def select_agent_node(state: AgentState) -> AgentState:
        domain_id = state["domain_id"]
        agent = engine.registry.get_agent(domain_id)
        return {
            "agent": agent,
            "trace": _append_trace(
                state,
                "select_agent",
                domain=domain_id,
                agent_backend=agent.backend_name,
            ),
        }

    def tool_policy_node(state: AgentState) -> AgentState:
        agent = state["agent"]
        tool_plan = agent.plan_tool_use(state["request"])
        return {
            "tool_plan": tool_plan,
            "trace": _append_trace(
                state,
                "tool_policy",
                used_tool=tool_plan.used_tool,
                needs_clarification=tool_plan.needs_clarification,
                tool_note=tool_plan.tool_note,
            ),
        }

    def tool_condition(state: AgentState) -> str:
        tool_plan = state["tool_plan"]
        if tool_plan.needs_clarification or tool_plan.used_tool in BOUNDARY_TOOLS:
            return "tool_boundary_response"
        return "prepare_retrieval"

    def tool_boundary_response_node(state: AgentState) -> AgentState:
        agent = state["agent"]
        tool_plan = state["tool_plan"]
        request = state["request"]
        if tool_plan.used_tool == "no_tool":
            response = agent._handle_no_tool(request)
        elif tool_plan.needs_clarification:
            response = AgentResponse(
                domain=agent.spec.domain_id,
                answer=tool_plan.clarification_question or agent.spec.clarification_policy,
                citations=(),
                needs_clarification=True,
                used_tool=tool_plan.used_tool,
                debug_trace=(),
                final_task_success=False,
            )
        else:
            response = AgentResponse(
                domain=agent.spec.domain_id,
                answer=agent.build_answer(
                    request=request,
                    hits=[],
                    used_tool=tool_plan.used_tool,
                    tool_note=tool_plan.tool_note,
                ),
                citations=(),
                needs_clarification=False,
                used_tool=tool_plan.used_tool,
                debug_trace=(),
                final_task_success=tool_plan.used_tool == "handoff_human_support",
            )
        return {
            "draft_response": response,
            "trace": _append_trace(
                state,
                "tool_boundary_response",
                used_tool=response.used_tool,
                needs_clarification=response.needs_clarification,
            ),
        }

    def prepare_retrieval_node(state: AgentState) -> AgentState:
        request = state["request"]
        agent = state["agent"]
        retrieval_result = run_retrieval_repair(
            query=request.query,
            dialog_history=request.dialog_history,
            domain=agent.spec.domain_id,
            retrieve=agent.retrieve_hits,
            min_retrieval_score=agent.spec.min_retrieval_score,
            query_expansion_mode=engine.query_expansion_mode,
            query_rewrite_backend=engine.query_rewrite_backend,
            config=engine.retrieval_repair_config,
            retriever_backend=agent.retriever.embedder.backend_name,
            retriever_notes=agent.retriever_trace_notes(),
        )
        trace = [
            *state.get("trace", []),
            *(
                {
                    **item,
                    "agent_backend": agent.backend_name,
                }
                for item in retrieval_result.trace
            ),
        ]
        return {
            "query_rewrite_result": retrieval_result.query_rewrite_result,
            "retrieval_query": retrieval_result.retrieval_query,
            "query_expansions": list(retrieval_result.query_expansions),
            "retrieval_repair_result": retrieval_result,
            "hits": retrieval_result.hits,
            "trace": trace,
        }

    def retrieval_prepare_trace_node(state: AgentState) -> AgentState:
        return {"trace": state.get("trace", [])}

    def retrieve_node(state: AgentState) -> AgentState:
        return {"hits": state.get("hits", []), "trace": state.get("trace", [])}

    def retrieval_condition(state: AgentState) -> str:
        hits = state.get("hits", [])
        agent = state["agent"]
        if not hits or hits[0].evidence_score < agent.spec.min_retrieval_score:
            return "no_evidence_refusal"
        return "draft_answer"

    def no_evidence_refusal_node(state: AgentState) -> AgentState:
        response = _make_no_evidence_response(state)
        return {
            "draft_response": response,
            "trace": _append_trace(
                state,
                "no_evidence_refusal",
                min_retrieval_score=state["agent"].spec.min_retrieval_score,
                top_score=round(state.get("hits", [])[0].score, 4) if state.get("hits") else None,
                top_raw_score=round(state.get("hits", [])[0].evidence_score, 4) if state.get("hits") else None,
            ),
        }

    def draft_answer_node(state: AgentState) -> AgentState:
        agent = state["agent"]
        request = state["request"]
        tool_plan = state["tool_plan"]
        hits = state.get("hits", [])
        answer = agent.build_answer(
            request=request,
            hits=hits,
            used_tool=tool_plan.used_tool,
            tool_note=tool_plan.tool_note,
        )
        answer = ensure_citation_markers(answer, hits)
        citations = agent._build_citations(hits)
        response = AgentResponse(
            domain=agent.spec.domain_id,
            answer=answer,
            citations=citations,
            needs_clarification=False,
            used_tool=tool_plan.used_tool,
            debug_trace=(),
            final_task_success=True,
        )
        return {
            "draft_response": response,
            "trace": _append_trace(
                state,
                "draft_answer",
                citation_count=len(citations),
                answer_chars=len(answer),
            ),
        }

    def grounding_verify_node(state: AgentState) -> AgentState:
        draft = state["draft_response"]
        result = verify_answer_grounding(draft.answer, draft.citations, state.get("hits", []))
        return {
            "grounding_result": result,
            "trace": _append_trace(
                state,
                "grounding_verify",
                **result.to_dict(),
            ),
        }

    def grounding_condition(state: AgentState) -> str:
        if state["grounding_result"].supported:
            return "review"
        return "grounding_refusal"

    def grounding_refusal_node(state: AgentState) -> AgentState:
        response = _make_grounding_refusal(state)
        return {
            "draft_response": response,
            "trace": _append_trace(
                state,
                "grounding_refusal",
                reason=state["grounding_result"].reason,
            ),
        }

    def review_node(state: AgentState) -> AgentState:
        if not review_loop:
            return {
                "final_response": state["draft_response"],
                "trace": _append_trace(state, "review_skipped"),
            }
        from src.review.multiagent_review import MultiAgentReviewLoop

        review_result = MultiAgentReviewLoop(
            router_confidence_threshold=engine.router_confidence_threshold
        ).review(state["request"], state["router_decision"], state["draft_response"])
        return {
            "review_result": review_result,
            "final_response": review_result.final_response,
            "trace": _append_trace(
                state,
                "review",
                verdict=review_result.review_verdict.to_dict(),
            ),
        }

    def finalize_node(state: AgentState) -> AgentState:
        response = state["final_response"]
        hits = state.get("hits", [])
        if response.citations:
            response = replace(response, answer=ensure_citation_markers(response.answer, hits))
        state_for_trace = {**state, "trace": _append_trace(state, "finalize")}
        return {"final_response": _response_with_trace(response, state_for_trace), "trace": state_for_trace["trace"]}

    graph = StateGraph(AgentState)
    graph.add_node("route", route_node)
    graph.add_node("fallback", fallback_node)
    graph.add_node("select_agent", select_agent_node)
    graph.add_node("tool_policy", tool_policy_node)
    graph.add_node("tool_boundary_response", tool_boundary_response_node)
    graph.add_node("prepare_retrieval", prepare_retrieval_node)
    graph.add_node("retrieval_prepare_trace", retrieval_prepare_trace_node)
    graph.add_node("retrieve", retrieve_node)
    graph.add_node("no_evidence_refusal", no_evidence_refusal_node)
    graph.add_node("draft_answer", draft_answer_node)
    graph.add_node("grounding_verify", grounding_verify_node)
    graph.add_node("grounding_refusal", grounding_refusal_node)
    graph.add_node("review", review_node)
    graph.add_node("finalize", finalize_node)

    graph.set_entry_point("route")
    graph.add_conditional_edges(
        "route",
        route_condition,
        {"fallback": "fallback", "select_agent": "select_agent"},
    )
    graph.add_edge("fallback", "review")
    graph.add_edge("select_agent", "tool_policy")
    graph.add_conditional_edges(
        "tool_policy",
        tool_condition,
        {
            "tool_boundary_response": "tool_boundary_response",
            "prepare_retrieval": "prepare_retrieval",
        },
    )
    graph.add_edge("tool_boundary_response", "review")
    graph.add_edge("prepare_retrieval", "retrieval_prepare_trace")
    graph.add_edge("retrieval_prepare_trace", "retrieve")
    graph.add_conditional_edges(
        "retrieve",
        retrieval_condition,
        {
            "no_evidence_refusal": "no_evidence_refusal",
            "draft_answer": "draft_answer",
        },
    )
    graph.add_edge("no_evidence_refusal", "review")
    graph.add_edge("draft_answer", "grounding_verify")
    graph.add_conditional_edges(
        "grounding_verify",
        grounding_condition,
        {"review": "review", "grounding_refusal": "grounding_refusal"},
    )
    graph.add_edge("grounding_refusal", "review")
    graph.add_edge("review", "finalize")
    graph.add_edge("finalize", END)
    return graph.compile()


def run_graph(
    engine: "RoutedAgentEngine",
    request: AgentRequest,
    *,
    mode: str = "routed",
    direct_domain: str | None = None,
    review_loop: bool = False,
) -> AgentState:
    graph = build_routed_agent_graph(engine, review_loop=review_loop)
    return graph.invoke(
        {
            "request": request,
            "mode": mode,
            "direct_domain": direct_domain,
            "trace": [],
        }
    )
