from __future__ import annotations

import unittest

from src.rag.knowledge import KnowledgeChunk
from src.rag.reranker import CrossEncoderReranker, build_reranker, rerank_hits
from src.rag.retriever import DomainRetriever
from src.runtime.types import DomainSpec, RetrievalHit


class FakeHybridEmbedder:
    backend_name = "hybrid"
    notes = ("fake_dense_for_unit_test",)

    def fit(self, texts: list[str]) -> None:
        self.texts = texts

    def encode(self, texts: list[str]) -> list[list[float]]:
        vectors: list[list[float]] = []
        for text in texts:
            lowered = text.lower()
            if "semantic needle" in lowered or "meaning query" in lowered:
                vectors.append([1.0, 0.0])
            else:
                vectors.append([0.0, 1.0])
        return vectors


class HybridRetrieverTest(unittest.TestCase):
    def test_hybrid_retriever_fuses_bm25_and_dense_hits(self) -> None:
        spec = DomainSpec(
            domain_id="demo",
            display_name="Demo",
            description="Demo domain",
            knowledge_source_paths=(),
            retrieval_top_k=2,
            clarification_policy="clarify",
            allowed_tools=("retrieve_knowledge",),
            system_prompt_template="system",
            min_retrieval_score=0.0,
        )
        chunks = [
            KnowledgeChunk(
                chunk_id="bm25-only",
                domain="demo",
                title="Exact alpha policy",
                source="unit",
                content="alpha appears only in the sparse document",
                tags=(),
            ),
            KnowledgeChunk(
                chunk_id="dense-only",
                domain="demo",
                title="Semantic policy",
                source="unit",
                content="semantic needle appears only in the dense document",
                tags=(),
            ),
            KnowledgeChunk(
                chunk_id="irrelevant",
                domain="demo",
                title="Other",
                source="unit",
                content="unrelated content",
                tags=(),
            ),
        ]

        retriever = DomainRetriever(spec, chunks, FakeHybridEmbedder())
        hits = retriever.retrieve("alpha meaning query", top_k=2)

        self.assertEqual([hit.chunk_id for hit in hits], ["bm25-only", "dense-only"])
        self.assertGreater(hits[0].score, 0.0)
        self.assertGreater(hits[1].score, 0.0)

    def test_reranker_promotes_fielded_query_match(self) -> None:
        hits = [
            RetrievalHit(
                chunk_id="generic",
                domain="demo",
                title="Who should complete this?",
                source="unit",
                content="Borrowers seeking a lower monthly payment on federal student loans.",
                score=1.0,
                tags=("Who should complete this?",),
            ),
            RetrievalHit(
                chunk_id="definition",
                domain="demo",
                title="Income-Driven Repayment",
                source="unit",
                content="IDR plans reduce monthly payment amounts based on income.",
                score=0.6,
                tags=("What is Income-Driven Repayment?",),
            ),
        ]

        reranked = rerank_hits("income driven repayment lower monthly payment IDR plan", hits)

        self.assertEqual(reranked[0].chunk_id, "definition")
        self.assertGreater(reranked[0].score, reranked[1].score)

    def test_reranker_keeps_no_lexical_evidence_below_policy_threshold(self) -> None:
        hits = [
            RetrievalHit(
                chunk_id="dense-noise",
                domain="demo",
                title="Unrelated",
                source="unit",
                content="This document is about a different policy area.",
                score=1.0,
                tags=(),
            )
        ]

        reranked = rerank_hits("zzzz qqqq xxxx yyyy", hits)

        self.assertLess(reranked[0].score, 0.09)

    def test_build_cross_encoder_reranker_without_loading_model(self) -> None:
        reranker = build_reranker(
            "cross-encoder",
            cross_encoder_model="models/bge-reranker-base",
            cross_encoder_batch_size=4,
            cpu_only=True,
        )

        self.assertIsInstance(reranker, CrossEncoderReranker)
        self.assertEqual(reranker.backend_name, "cross-encoder")
        self.assertIn("batch_size=4", reranker.notes)


if __name__ == "__main__":
    unittest.main()
