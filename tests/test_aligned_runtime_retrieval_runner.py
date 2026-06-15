from __future__ import annotations

import unittest

from src.eval.aligned_runtime_retrieval_runner import _classify_failure, runtime_config_for_variant
from src.runtime.config_loader import RuntimeConfig


class AlignedRuntimeRetrievalRunnerTest(unittest.TestCase):
    def test_route_error_is_not_attributed_to_retriever(self) -> None:
        primary, contributing, tags, _ = _classify_failure(
            gold_chunk_covered=True,
            route_correct=False,
            oracle_hit_at_20=True,
            routed_hit_at_20=False,
            query_only_rank=3,
            rewrite_rank=3,
        )

        self.assertEqual(primary, "router")
        self.assertEqual(contributing, ["router"])
        self.assertIn("wrong_route", tags)

    def test_chunk_index_failure_precedes_router_failure(self) -> None:
        primary, contributing, tags, _ = _classify_failure(
            gold_chunk_covered=False,
            route_correct=False,
            oracle_hit_at_20=False,
            routed_hit_at_20=False,
            query_only_rank=None,
            rewrite_rank=None,
        )

        self.assertEqual(primary, "chunk_index")
        self.assertEqual(contributing, ["chunk_index"])
        self.assertIn("gold_chunk_not_covered", tags)

    def test_success_has_no_failure_layer(self) -> None:
        primary, contributing, tags, notes = _classify_failure(
            gold_chunk_covered=True,
            route_correct=True,
            oracle_hit_at_20=True,
            routed_hit_at_20=True,
            query_only_rank=1,
            rewrite_rank=1,
        )

        self.assertEqual(primary, "none")
        self.assertEqual(contributing, [])
        self.assertEqual(tags, [])
        self.assertEqual(notes, "")

    def test_runtime_variant_maps_dense_variants_to_hybrid_backend(self) -> None:
        config = RuntimeConfig(embedding_backend="tfidf", sentence_transformer_model="")

        dense_config = runtime_config_for_variant(config, "dense_only")
        hybrid_config = runtime_config_for_variant(config, "hybrid_rrf")
        bm25_config = runtime_config_for_variant(config, "bm25_only")

        self.assertEqual(dense_config.embedding_backend, "hybrid")
        self.assertEqual(dense_config.retrieval_variant, "dense_only")
        self.assertTrue(dense_config.sentence_transformer_model)
        self.assertEqual(hybrid_config.embedding_backend, "hybrid")
        self.assertEqual(hybrid_config.retrieval_variant, "hybrid_rrf")
        self.assertEqual(bm25_config.embedding_backend, "tfidf")
        self.assertEqual(bm25_config.retrieval_variant, "bm25_only")


if __name__ == "__main__":
    unittest.main()
