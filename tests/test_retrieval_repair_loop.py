from __future__ import annotations

import unittest

from src.agents.base import DomainAgent, ToolPlan
from src.agents.generators import TemplateAnswerGenerator
from src.runtime.engine import RoutedAgentEngine
from src.runtime.retrieval_repair import RetrievalRepairConfig, run_retrieval_repair
from src.runtime.types import AgentRequest, DomainSpec, RetrievalHit, RouterDecision


def _hit(chunk_id: str, score: float) -> RetrievalHit:
    return RetrievalHit(
        chunk_id=chunk_id,
        domain="medicare",
        title=f"Title {chunk_id}",
        source="unit",
        content="Evidence content.",
        score=score,
        raw_score=score,
        tags=(),
        retrieval_backend="unit",
    )


class RetrievalRepairLoopTest(unittest.TestCase):
    def test_enabled_loop_uses_raw_query_before_d_stage_rewrite(self) -> None:
        calls: list[str] = []

        def retrieve(query: str) -> list[RetrievalHit]:
            calls.append(query)
            if "Initial Enrollment Period" in query:
                return [_hit("rewritten", 0.9)]
            return [_hit("raw", 0.01)]

        result = run_retrieval_repair(
            query="late enrollment penalty",
            dialog_history=(),
            domain="medicare",
            retrieve=retrieve,
            min_retrieval_score=0.2,
            query_expansion_mode="adaptive",
            query_rewrite_backend="rules",
            config=RetrievalRepairConfig(enabled=True),
        )

        self.assertEqual(calls[0], "late enrollment penalty")
        self.assertIn("Initial Enrollment Period", calls[1])
        self.assertEqual([attempt.attempt_type for attempt in result.attempts], ["raw_query", "repair_rewritten_query"])
        self.assertEqual(result.hits[0].chunk_id, "rewritten")

    def test_contextualization_only_runs_for_context_dependent_query(self) -> None:
        calls: list[str] = []

        def retrieve(query: str) -> list[RetrievalHit]:
            calls.append(query)
            if "replacement permit" in query:
                return [_hit("history", 0.8)]
            return [_hit("raw", 0.01)]

        result = run_retrieval_repair(
            query="what about that",
            dialog_history=("agent: first order a replacement permit",),
            domain="dmv",
            retrieve=retrieve,
            min_retrieval_score=0.2,
            query_expansion_mode="adaptive",
            query_rewrite_backend="rules",
            config=RetrievalRepairConfig(enabled=True),
        )

        self.assertEqual(calls[0], "what about that")
        self.assertIn("replacement permit", calls[1])
        self.assertEqual(result.query_sufficiency.status, "needs_history")
        self.assertEqual(result.history_resolution.status, "contextualized")
        self.assertEqual(result.hits[0].chunk_id, "history")

    def test_standalone_query_does_not_inject_history_when_evidence_is_weak(self) -> None:
        calls: list[str] = []

        def retrieve(query: str) -> list[RetrievalHit]:
            calls.append(query)
            return [_hit("weak", 0.01)]

        result = run_retrieval_repair(
            query="replacement license address policy",
            dialog_history=("agent: unrelated prior answer about insurance",),
            domain="dmv",
            retrieve=retrieve,
            min_retrieval_score=0.2,
            query_expansion_mode="adaptive",
            query_rewrite_backend="rules",
            config=RetrievalRepairConfig(enabled=True),
        )

        self.assertEqual(calls, ["replacement license address policy"])
        self.assertEqual(result.query_sufficiency.status, "standalone")
        self.assertIsNone(result.history_resolution)
        self.assertEqual(result.status, "evidence_weak")

    def test_max_attempts_bounds_history_then_rewrite_loop(self) -> None:
        calls: list[str] = []

        def retrieve(query: str) -> list[RetrievalHit]:
            calls.append(query)
            return [_hit(f"weak-{len(calls)}", 0.01)]

        result = run_retrieval_repair(
            query="what about that",
            dialog_history=("agent: late enrollment penalty",),
            domain="medicare",
            retrieve=retrieve,
            min_retrieval_score=0.2,
            query_expansion_mode="adaptive",
            query_rewrite_backend="rules",
            config=RetrievalRepairConfig(enabled=True, max_retrieval_attempts=2),
        )

        self.assertEqual(len(calls), 2)
        self.assertEqual(result.attempt_count, 2)
        self.assertEqual(result.attempts[-1].attempt_type, "history_contextualized_query")
        self.assertEqual(result.status, "evidence_weak")

    def test_disabled_mode_preserves_legacy_rewrite_before_retrieval(self) -> None:
        calls: list[str] = []

        def retrieve(query: str) -> list[RetrievalHit]:
            calls.append(query)
            return [_hit("legacy", 0.9)]

        result = run_retrieval_repair(
            query="late enrollment penalty",
            dialog_history=(),
            domain="medicare",
            retrieve=retrieve,
            min_retrieval_score=0.2,
            query_expansion_mode="adaptive",
            query_rewrite_backend="rules",
            config=RetrievalRepairConfig(enabled=False),
        )

        self.assertNotEqual(calls[0], "late enrollment penalty")
        self.assertIn("Initial Enrollment Period", calls[0])
        self.assertEqual(result.status, "legacy")
        self.assertEqual(result.attempts[0].attempt_type, "legacy_rewrite_then_retrieve")

    def test_non_retrieval_tool_path_bypasses_retrieval_repair(self) -> None:
        class NoToolAgent(DomainAgent):
            def plan_tool_use(self, request: AgentRequest) -> ToolPlan:
                return ToolPlan(used_tool="no_tool", needs_clarification=False)

        spec = DomainSpec(
            domain_id="demo",
            display_name="Demo",
            description="Demo",
            knowledge_source_paths=(),
            retrieval_top_k=3,
            clarification_policy="clarify",
            allowed_tools=("retrieve_knowledge",),
            system_prompt_template="system",
            min_retrieval_score=0.2,
        )
        agent = NoToolAgent(
            spec,
            retriever=object(),
            answer_generator=TemplateAnswerGenerator(),
            retrieval_repair_config=RetrievalRepairConfig(enabled=True),
        )
        response = agent.handle(
            AgentRequest(query="use previous context", dialog_history=("user: prior text",)),
            RouterDecision(domain="demo", confidence=1.0, reason="unit", top2_domains=("demo",)),
        )

        stages = [item["stage"] for item in response.debug_trace]
        self.assertEqual(response.used_tool, "no_tool")
        self.assertNotIn("retrieval_repair_start", stages)
        self.assertNotIn("retrieval_attempt", stages)

    def test_classic_and_langgraph_use_shared_repair_trace_when_enabled(self) -> None:
        engine = RoutedAgentEngine.from_defaults(
            embedding_backend="tfidf",
            response_mode="template",
            agent_backend="native",
            query_expansion_mode="adaptive",
            query_rewrite_backend="rules",
            rerank_backend="none",
            retrieval_repair_config=RetrievalRepairConfig(enabled=True),
        )
        request = AgentRequest(query="Medicare Part B late enrollment penalty", debug=True)

        _, classic_response = engine.run(request, mode="direct", direct_domain="medicare")
        _, graph_response = engine.run_graph(request, mode="direct", direct_domain="medicare")

        classic_trace = list(classic_response.debug_trace)
        graph_trace = list(graph_response.debug_trace)
        for trace in (classic_trace, graph_trace):
            stages = [item["stage"] for item in trace]
            self.assertIn("retrieval_repair_start", stages)
            self.assertIn("retrieval_attempt", stages)
            self.assertIn("retrieval_repair_summary", stages)
            first_attempt = next(item for item in trace if item["stage"] == "retrieval_attempt")
            self.assertEqual(first_attempt["attempt_type"], "raw_query")
            self.assertEqual(first_attempt["retrieval_query"], request.query)


if __name__ == "__main__":
    unittest.main()
