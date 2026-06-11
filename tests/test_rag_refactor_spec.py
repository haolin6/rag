from __future__ import annotations

import unittest
from pathlib import Path

from src.agents.base import DomainAgent
from src.agents.generators import TemplateAnswerGenerator
from src.rag.knowledge import KnowledgeChunk
from src.rag.reranker import CrossEncoderReranker, build_reranker
from src.rag.retriever import DomainRetriever
from src.runtime.query_expansion import rewrite_query_for_domain
from src.runtime.run_logging import build_structured_run_log, write_run_log
from src.runtime.types import AgentRequest, DomainSpec, RetrievalHit, RouterDecision


class FakeEmbedder:
    backend_name = "tfidf"
    notes = ("fake",)

    def fit(self, texts: list[str]) -> None:
        self.texts = texts

    def encode(self, texts: list[str]):
        return [[1.0, 0.0] if "alpha" in text.lower() else [0.0, 1.0] for text in texts]


class FakeReranker:
    backend_name = "fake_high_score"
    notes = ("sets_rerank_score_high",)

    def rerank(self, query: str, hits: list[RetrievalHit]) -> list[RetrievalHit]:
        from dataclasses import replace

        _ = query
        return [replace(hit, score=0.99) for hit in hits]


def demo_spec(**kwargs) -> DomainSpec:
    payload = {
        "domain_id": "demo",
        "display_name": "Demo",
        "description": "Demo domain",
        "knowledge_source_paths": (),
        "retrieval_top_k": 2,
        "clarification_policy": "please clarify",
        "allowed_tools": ("retrieve_knowledge",),
        "system_prompt_template": "system",
        "min_retrieval_score": 0.5,
    }
    payload.update(kwargs)
    return DomainSpec(**payload)


class RagRefactorSpecTest(unittest.TestCase):
    def test_query_rewrite_rules_can_be_disabled(self) -> None:
        query = "Part B 晚注册罚金？"
        disabled = rewrite_query_for_domain(
            query,
            "medicare",
            rewrite_backend="none",
            expansion_mode="full",
        )
        enabled = rewrite_query_for_domain(
            query,
            "medicare",
            rewrite_backend="rules",
            expansion_mode="full",
        )

        self.assertEqual(disabled.rewritten_query, query)
        self.assertFalse(disabled.rewrite_changed)
        self.assertNotEqual(enabled.rewritten_query, query)
        self.assertIn("medicare_late_enrollment_penalty", enabled.expansion_rules)
        self.assertTrue(enabled.preserved_intent)

    def test_no_evidence_gate_uses_raw_retrieval_score_not_rerank_score(self) -> None:
        class StubRetriever:
            embedder = type("EmbedderMeta", (), {"backend_name": "stub", "notes": ()})()
            reranker = FakeReranker()

            def retrieve(self, query: str, top_k: int | None = None):
                _ = query
                _ = top_k
                return [
                    RetrievalHit(
                        chunk_id="low-raw",
                        domain="demo",
                        title="Low raw score",
                        source="unit",
                        content="alpha evidence",
                        score=0.99,
                        raw_score=0.01,
                        tags=(),
                    )
                ]

        agent = DomainAgent(demo_spec(), StubRetriever(), TemplateAnswerGenerator())
        response = agent.handle(
            AgentRequest(query="alpha"),
            RouterDecision("demo", 1.0, "direct", ("demo",), {"demo": 1.0}),
        )

        self.assertTrue(response.needs_clarification)
        self.assertFalse(response.citations)
        self.assertFalse(response.final_task_success)

    def test_hybrid_candidate_k_defaults_keep_existing_result_shape(self) -> None:
        spec = demo_spec(
            retrieval_top_k=1,
            bm25_candidate_k=None,
            dense_candidate_k=None,
            rrf_rank_constant=60,
            min_retrieval_score=0.0,
        )
        chunks = [
            KnowledgeChunk("alpha", "demo", "Alpha", "unit", "alpha sparse", ()),
            KnowledgeChunk("beta", "demo", "Beta", "unit", "beta text", ()),
        ]
        retriever = DomainRetriever(spec, chunks, FakeEmbedder(), retrieval_variant="bm25_only")
        hits = retriever.retrieve("alpha", top_k=1)

        self.assertEqual(len(hits), 1)
        self.assertEqual(hits[0].chunk_id, "alpha")
        self.assertEqual(hits[0].retrieval_backend, "bm25_only")
        self.assertEqual(hits[0].raw_score, hits[0].score)

    def test_cross_encoder_variants_build_without_loading_model(self) -> None:
        for backend in ("cross_encoder_raw", "cross_encoder_top10", "cross_encoder_fused"):
            reranker = build_reranker(
                backend,
                cross_encoder_model="models/bge-reranker-base",
                cross_encoder_batch_size=2,
                cross_encoder_top_n=5,
                cross_encoder_fusion_weight=0.7,
                cpu_only=True,
            )
            self.assertIsInstance(reranker, CrossEncoderReranker)

    def test_structured_run_log_schema_contains_spec_fields(self) -> None:
        payload = build_structured_run_log(
            runtime_config={"embedding_backend": "tfidf", "rerank_backend": "none"},
            domain_config={"domain": "demo", "retrieval_top_k": 2},
            original_query="alpha",
            result={
                "response": {
                    "answer": "answer [1]",
                    "citations": [{"chunk_id": "c1"}],
                    "debug_trace": [
                        {
                            "stage": "query_rewrite",
                            "rewritten_query": "alpha expanded",
                            "rewrite_backend": "rules",
                            "expansion_rules": ["demo_rule"],
                        },
                        {
                            "stage": "retrieve",
                            "backend": "tfidf",
                            "top_hits": [{"chunk_id": "c1", "score": 0.8, "raw_score": 0.8}],
                        },
                        {"stage": "grounding_verify", "supported": True},
                    ],
                }
            },
            run_id="unit",
        )
        path = write_run_log(payload, log_dir=Path("reports/runtime_logs/unit_test"), prefix="spec")

        self.assertEqual(payload["run_id"], "unit")
        self.assertEqual(payload["rewritten_query"], "alpha expanded")
        self.assertIn("raw_retrieval_hits", payload)
        self.assertTrue(path.exists())


if __name__ == "__main__":
    unittest.main()
