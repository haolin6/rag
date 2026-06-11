from __future__ import annotations

import unittest
from pathlib import Path

from src.runtime.config_loader import load_runtime_config
from src.runtime.engine import RoutedAgentEngine
from src.runtime.run_logging import write_run_log
from src.runtime.types import AgentRequest


class LangGraphSmokeTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.engine = RoutedAgentEngine.from_defaults(
            embedding_backend="tfidf",
            agent_backend="native",
            response_mode="template",
            query_expansion_mode="adaptive",
        )

    def test_langgraph_review_answer_has_trace_grounding_and_citations(self) -> None:
        result = self.engine.run_with_review_graph(
            AgentRequest(
                query="Medicare Part B late enrollment penalty 晚注册会不会有罚金？",
                debug=True,
            )
        )

        final_response = result.final_response
        stages = [item["stage"] for item in final_response.debug_trace]

        self.assertEqual(result.router_decision.domain, "medicare")
        self.assertFalse(final_response.needs_clarification)
        self.assertTrue(final_response.citations)
        self.assertIn("[1]", final_response.answer)
        self.assertIn("route", stages)
        self.assertIn("retrieve", stages)
        self.assertIn("grounding_verify", stages)
        self.assertIn("review", stages)
        self.assertTrue(result.review_verdict.final_answer_supported)

    def test_langgraph_refuses_when_direct_domain_has_no_evidence(self) -> None:
        router_decision, response = self.engine.run_graph(
            AgentRequest(query="zzzz qqqq xxxx yyyy", debug=True),
            mode="direct",
            direct_domain="medicare",
        )

        stages = [item["stage"] for item in response.debug_trace]

        self.assertEqual(router_decision.domain, "medicare")
        self.assertTrue(response.needs_clarification)
        self.assertFalse(response.final_task_success)
        self.assertFalse(response.citations)
        self.assertIn("不能给出政策结论", response.answer)
        self.assertIn("no_evidence_refusal", stages)

    def test_runtime_config_loads_github_safe_defaults(self) -> None:
        config = load_runtime_config(Path("configs/runtime/default.yaml"))

        self.assertEqual(config.embedding_backend, "tfidf")
        self.assertEqual(config.sentence_transformer_model, "")
        self.assertEqual(config.rerank_backend, "none")
        self.assertEqual(config.agent_backend, "native")
        self.assertEqual(config.response_mode, "template")
        self.assertTrue(config.cpu_only)
        self.assertEqual(config.dense_index_backend, "none")
        self.assertEqual(config.query_expansion_mode, "adaptive")
        self.assertEqual(config.orchestration, "classic")
        self.assertEqual(config.log_dir.name, "runtime_logs")
        self.assertFalse(config.grounding.claim_level_enabled)
        self.assertEqual(config.grounding.mode, "off")

    def test_runtime_config_loads_local_full_profile(self) -> None:
        config = load_runtime_config(Path("configs/runtime/local_full.yaml"))

        self.assertEqual(config.embedding_backend, "hybrid")
        self.assertEqual(Path(config.sentence_transformer_model).parts[-2:], ("models", "bge-small-zh-v1.5"))
        self.assertEqual(config.rerank_backend, "cross-encoder")
        self.assertEqual(config.cross_encoder_model.parts[-2:], ("models", "bge-reranker-base"))
        self.assertEqual(config.agent_backend, "native")
        self.assertEqual(config.response_mode, "template")
        self.assertFalse(config.cpu_only)
        self.assertEqual(config.query_expansion_mode, "adaptive")
        self.assertEqual(config.orchestration, "classic")
        self.assertEqual(config.log_dir.name, "runtime_logs")
        self.assertFalse(config.grounding.claim_level_enabled)
        self.assertEqual(config.grounding.mode, "off")

    def test_run_logger_writes_json_file(self) -> None:
        temp_dir = Path("reports/runtime_logs/unit_test")
        log_path = write_run_log(
            {"request": {"query": "test"}, "result": {"status": "ok"}},
            log_dir=temp_dir,
            prefix="unit",
        )

        self.assertTrue(log_path.exists())
        self.assertTrue(log_path.name.startswith("unit_"))
        self.assertIn('"status": "ok"', log_path.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
