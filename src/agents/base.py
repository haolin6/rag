from __future__ import annotations

from dataclasses import dataclass

from src.agents.generators import TemplateAnswerGenerator
from src.rag.retriever import DomainRetriever
from src.runtime.retrieval_repair import RetrievalRepairConfig, run_retrieval_repair
from src.runtime.types import AgentRequest, AgentResponse, Citation, DomainSpec, RetrievalHit, RouterDecision


@dataclass(frozen=True)
class ToolPlan:
    used_tool: str
    needs_clarification: bool
    clarification_question: str = ""
    tool_note: str = ""


def _public_tool_note(note: str) -> str:
    note_map = {
        "default_policy_retrieval": "当前问题按一般政策检索处理。",
        "generic_policy_question": "当前问题按一般政策检索处理。",
        "matched_explicit_no_tool_constraint": "用户已明确要求只基于现有上下文处理。",
        "contact_request_without_matching_tool": "当前问题没有匹配到需要后台查询的状态类工具。",
        "application_status_with_identifier": "当前问题包含申请状态查询线索。",
        "application_status_need_id": "当前问题需要先补充申请编号。",
        "loan_servicer_with_identifier": "当前问题包含贷款服务状态查询线索。",
        "loan_servicer_need_account_context": "当前问题需要先补充账户信息。",
    }
    return note_map.get(note, note)


class DomainAgent:
    backend_name = "native"

    def __init__(
        self,
        spec: DomainSpec,
        retriever: DomainRetriever,
        answer_generator: TemplateAnswerGenerator,
        query_expansion_mode: str = "adaptive",
        query_rewrite_backend: str = "rules",
        retrieval_repair_config: RetrievalRepairConfig | None = None,
    ) -> None:
        self.spec = spec
        self.retriever = retriever
        self.answer_generator = answer_generator
        self.query_expansion_mode = query_expansion_mode
        self.query_rewrite_backend = query_rewrite_backend
        self.retrieval_repair_config = retrieval_repair_config or RetrievalRepairConfig()

    def plan_tool_use(self, request: AgentRequest) -> ToolPlan:
        _ = request
        return ToolPlan(used_tool="retrieve_knowledge", needs_clarification=False)

    def _build_citations(self, hits: list[RetrievalHit]) -> tuple[Citation, ...]:
        return tuple(hit.to_citation() for hit in hits)

    def retrieve_hits(self, query: str) -> list[RetrievalHit]:
        return self.retriever.retrieve(query, top_k=self.spec.retrieval_top_k)

    def retriever_trace_notes(self) -> list[str]:
        return [
            *self.retriever.embedder.notes,
            f"retrieval_variant={self.retriever.retrieval_variant or 'default'}",
            f"dense_index_backend={self.retriever.dense_index_backend}",
            f"rerank={self.retriever.reranker.backend_name}",
            *self.retriever.reranker.notes,
        ]

    def build_answer(
        self,
        request: AgentRequest,
        hits: list[RetrievalHit],
        used_tool: str,
        tool_note: str = "",
    ) -> str:
        return self.answer_generator.generate(
            request=request,
            spec=self.spec,
            hits=hits,
            used_tool=used_tool,
            tool_note=tool_note,
        )

    def _handle_no_tool(self, request: AgentRequest) -> AgentResponse:
        if request.dialog_history:
            last_entry = request.dialog_history[-1]
            if "：" in last_entry:
                _, _, content = last_entry.partition("：")
            else:
                content = last_entry
            answer = f"基于你刚才提供的内容，我先只用现有上下文处理：{content.strip()}"
        else:
            answer = "当前上下文里没有足够的已给定内容可直接总结，请把相关规则或文本贴出来。"
        return AgentResponse(
            domain=self.spec.domain_id,
            answer=answer,
            citations=(),
            needs_clarification=not bool(request.dialog_history),
            used_tool="no_tool",
            debug_trace=(),
            final_task_success=bool(request.dialog_history),
        )

    def handle(self, request: AgentRequest, router_decision: RouterDecision) -> AgentResponse:
        debug_trace: list[dict[str, object]] = [
            {
                "stage": "router_handoff",
                "domain": router_decision.domain,
                "confidence": round(router_decision.confidence, 4),
                "reason": router_decision.reason,
            }
        ]
        tool_plan = self.plan_tool_use(request)
        debug_trace.append(
            {
                "stage": "tool_plan",
                "agent_backend": self.backend_name,
                "used_tool": tool_plan.used_tool,
                "needs_clarification": tool_plan.needs_clarification,
                "tool_note": tool_plan.tool_note,
            }
        )

        if tool_plan.used_tool == "no_tool":
            base_response = self._handle_no_tool(request)
            return AgentResponse(
                domain=base_response.domain,
                answer=base_response.answer,
                citations=base_response.citations,
                needs_clarification=base_response.needs_clarification,
                used_tool=base_response.used_tool,
                debug_trace=tuple(debug_trace),
                final_task_success=base_response.final_task_success,
            )

        if tool_plan.needs_clarification:
            return AgentResponse(
                domain=self.spec.domain_id,
                answer=tool_plan.clarification_question or self.spec.clarification_policy,
                citations=(),
                needs_clarification=True,
                used_tool=tool_plan.used_tool,
                debug_trace=tuple(debug_trace),
                final_task_success=False,
            )

        if tool_plan.used_tool == "handoff_human_support":
            answer = self.build_answer(
                request=request,
                hits=[],
                used_tool=tool_plan.used_tool,
                tool_note=tool_plan.tool_note,
            )
            return AgentResponse(
                domain=self.spec.domain_id,
                answer=answer,
                citations=(),
                needs_clarification=False,
                used_tool=tool_plan.used_tool,
                debug_trace=tuple(debug_trace),
                final_task_success=True,
            )

        if tool_plan.used_tool in {"query_application_status", "query_loan_servicer_status"}:
            answer = self.build_answer(
                request=request,
                hits=[],
                used_tool=tool_plan.used_tool,
                tool_note=tool_plan.tool_note,
            )
            return AgentResponse(
                domain=self.spec.domain_id,
                answer=answer,
                citations=(),
                needs_clarification=False,
                used_tool=tool_plan.used_tool,
                debug_trace=tuple(debug_trace),
                final_task_success=False,
            )

        retrieval_result = run_retrieval_repair(
            query=request.query,
            dialog_history=request.dialog_history,
            domain=self.spec.domain_id,
            retrieve=self.retrieve_hits,
            min_retrieval_score=self.spec.min_retrieval_score,
            query_expansion_mode=self.query_expansion_mode,
            query_rewrite_backend=self.query_rewrite_backend,
            config=self.retrieval_repair_config,
            retriever_backend=self.retriever.embedder.backend_name,
            retriever_notes=self.retriever_trace_notes(),
        )
        hits = retrieval_result.hits
        debug_trace.extend(
            {
                **item,
                "agent_backend": self.backend_name,
            }
            for item in retrieval_result.trace
        )

        if not hits or hits[0].evidence_score < self.spec.min_retrieval_score:
            answer = (
                f"我已经把问题分到 {self.spec.display_name}，但当前证据还不够稳。"
                f"{self.spec.clarification_policy}"
            )
            return AgentResponse(
                domain=self.spec.domain_id,
                answer=answer,
                citations=(),
                needs_clarification=True,
                used_tool=tool_plan.used_tool,
                debug_trace=tuple(debug_trace),
                final_task_success=False,
            )

        answer = self.build_answer(
            request=request,
            hits=hits,
            used_tool=tool_plan.used_tool,
            tool_note=tool_plan.tool_note,
        )
        citations = self._build_citations(hits)
        return AgentResponse(
            domain=self.spec.domain_id,
            answer=answer,
            citations=citations,
            needs_clarification=False,
            used_tool=tool_plan.used_tool,
            debug_trace=tuple(debug_trace),
            final_task_success=True,
        )


class StudentaidDomainAgent(DomainAgent):
    def plan_tool_use(self, request: AgentRequest) -> ToolPlan:
        from src.eval.run_tool_decision_rule_router_v1 import classify_case

        decision = classify_case(request.query, list(request.dialog_history))
        predicted_need_tool = bool(decision.get("predicted_need_tool", False))
        predicted_tool = str(decision.get("predicted_tool", "") or "")
        predicted_need_clarification = bool(decision.get("predicted_need_clarification", False))
        notes = _public_tool_note(str(decision.get("notes", "") or ""))

        if not predicted_need_tool:
            if request.dialog_history:
                return ToolPlan(
                    used_tool="no_tool",
                    needs_clarification=False,
                    tool_note="用户已明确要求只基于现有上下文处理。",
                )
            return ToolPlan(used_tool="retrieve_knowledge", needs_clarification=False, tool_note=notes)

        if predicted_tool == "handoff_human_support":
            return ToolPlan(
                used_tool=predicted_tool,
                needs_clarification=False,
                tool_note="当前场景应升级人工支持。",
            )

        if predicted_tool in {"query_application_status", "query_loan_servicer_status"}:
            clarification_question = (
                "要继续这类状态查询，我需要你先补充申请编号或账户末四位。"
                if predicted_need_clarification
                else ""
            )
            return ToolPlan(
                used_tool=predicted_tool,
                needs_clarification=predicted_need_clarification,
                clarification_question=clarification_question,
                tool_note=notes,
            )

        return ToolPlan(used_tool="retrieve_knowledge", needs_clarification=False, tool_note=notes)
