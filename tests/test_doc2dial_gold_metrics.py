from __future__ import annotations

import unittest

from src.eval.doc2dial_gold_utils import compute_gold_metrics


class Doc2DialGoldMetricsTest(unittest.TestCase):
    def test_span_hit_uses_span_id_intersection_and_any_gold_span(self) -> None:
        cases = [
            {
                "id": "case-1",
                "domain": "ssa",
                "doc_id": "doc-1",
                "da": "query_solution",
                "query": "question",
                "gold_spans": ["2", "3"],
            }
        ]
        predictions = [
            {
                "id": "case-1",
                "latency_ms": 2.0,
                "top_hits": [
                    {"chunk_id": "a", "doc_id": "doc-1", "span_ids": ["9"]},
                    {"chunk_id": "b", "doc_id": "doc-1", "span_ids": ["3"]},
                ],
            }
        ]

        details, metrics = compute_gold_metrics(cases, predictions, top_k=20)

        self.assertEqual(details[0]["matched_rank"], 2)
        self.assertEqual(metrics["span_hit_at_1"], 0.0)
        self.assertEqual(metrics["span_hit_at_5"], 1.0)
        self.assertEqual(metrics["span_mrr"], 0.5)

    def test_same_span_id_in_wrong_doc_is_not_a_span_hit(self) -> None:
        cases = [
            {
                "id": "case-1",
                "domain": "ssa",
                "doc_id": "doc-1",
                "da": "query_solution",
                "query": "question",
                "gold_spans": ["2"],
            }
        ]
        predictions = [
            {
                "id": "case-1",
                "latency_ms": 2.0,
                "top_hits": [
                    {"chunk_id": "wrong-doc", "doc_id": "doc-2", "span_ids": ["2"]},
                    {"chunk_id": "right-doc", "doc_id": "doc-1", "span_ids": ["2"]},
                ],
            }
        ]

        details, metrics = compute_gold_metrics(cases, predictions, top_k=20)

        self.assertEqual(details[0]["matched_rank"], 2)
        self.assertEqual(metrics["span_hit_at_1"], 0.0)
        self.assertEqual(metrics["span_hit_at_5"], 1.0)

    def test_rerank_changes_order_without_changing_candidate_set(self) -> None:
        cases = [
            {
                "id": "case-1",
                "domain": "ssa",
                "doc_id": "doc-1",
                "da": "query_solution",
                "query": "question",
                "gold_spans": ["2"],
            }
        ]
        baseline = [
            {
                "id": "case-1",
                "latency_ms": 1.0,
                "top_hits": [
                    {"chunk_id": "a", "doc_id": "doc-1", "span_ids": ["9"]},
                    {"chunk_id": "b", "doc_id": "doc-1", "span_ids": ["2"]},
                ],
            }
        ]
        reranked = [
            {
                "id": "case-1",
                "latency_ms": 1.0,
                "top_hits": [
                    {"chunk_id": "b", "doc_id": "doc-1", "span_ids": ["2"]},
                    {"chunk_id": "a", "doc_id": "doc-1", "span_ids": ["9"]},
                ],
            }
        ]

        _, metrics = compute_gold_metrics(cases, reranked, top_k=20, baseline_predictions=baseline)

        self.assertEqual(metrics["span_hit_at_1"], 1.0)
        self.assertEqual(metrics["rerank_changed_top1_rate"], 1.0)
        self.assertEqual(metrics["rerank_promoted_gold_count"], 1.0)
        self.assertEqual(metrics["rerank_demoted_gold_count"], 0.0)
        self.assertEqual(metrics["candidate_set_mismatch_count"], 0.0)


if __name__ == "__main__":
    unittest.main()
