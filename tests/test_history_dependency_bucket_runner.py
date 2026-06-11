from __future__ import annotations

import unittest

from src.eval.history_dependency_bucket_runner import (
    build_history_query,
    classify_history_dependency,
    selected_recent_history,
    should_consider_case,
)


class HistoryDependencyBucketRunnerTest(unittest.TestCase):
    def test_query_miss_history_hit_is_required(self) -> None:
        verdict = classify_history_dependency(query_only_rank=None, history_rank=7)
        self.assertEqual(verdict.bucket, "history_required")

    def test_query_top5_hit_without_history_gain_is_unneeded(self) -> None:
        verdict = classify_history_dependency(query_only_rank=2, history_rank=2)
        self.assertEqual(verdict.bucket, "history_unneeded")

    def test_query_hit_history_miss_is_harmful(self) -> None:
        verdict = classify_history_dependency(query_only_rank=4, history_rank=None)
        self.assertEqual(verdict.bucket, "history_harmful")

    def test_significant_rank_drop_is_harmful(self) -> None:
        verdict = classify_history_dependency(query_only_rank=3, history_rank=8)
        self.assertEqual(verdict.bucket, "history_harmful")

    def test_both_miss_is_retrieval_hard(self) -> None:
        verdict = classify_history_dependency(query_only_rank=None, history_rank=None)
        self.assertEqual(verdict.bucket, "retrieval_hard")

    def test_no_history_case_is_not_considered(self) -> None:
        self.assertFalse(should_consider_case({"dialog_history": [], "gold_spans": ["1"]}))
        self.assertFalse(should_consider_case({"dialog_history": ["user: prior"], "gold_spans": []}))
        self.assertTrue(should_consider_case({"dialog_history": ["user: prior"], "gold_spans": ["1"]}))

    def test_history_query_uses_recent_history_only(self) -> None:
        history = [f"user: turn {index}" for index in range(6)]
        selected = selected_recent_history(history, max_history_turns=4)
        self.assertEqual(selected, history[-4:])
        self.assertEqual(build_history_query("current?", selected), "user: turn 2 user: turn 3 user: turn 4 user: turn 5 current?")


if __name__ == "__main__":
    unittest.main()
