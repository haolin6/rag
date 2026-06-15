from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from src.eval.retrieval_query_ablation_runner import build_retrieval_query, run_retrieval_query_ablation
from src.runtime.config_loader import REPO_ROOT


class RetrievalQueryAblationRunnerTest(unittest.TestCase):
    def test_build_retrieval_query_variants_do_not_mutate_case(self) -> None:
        case = {
            "query": "What about that?",
            "dialog_history": [
                "user: I need to renew my vehicle registration",
                "agent: Do you have insurance?",
                "user: yes, I have insurance",
                "agent: Then you can continue the DMV renewal process.",
            ],
        }

        self.assertEqual(
            build_retrieval_query(
                case,
                "current_query_only",
                domain="dmv",
                query_expansion_mode="none",
                query_rewrite_backend="rules",
            ),
            "What about that?",
        )
        self.assertIn(
            "yes, I have insurance",
            build_retrieval_query(
                case,
                "last_user_plus_query",
                domain="dmv",
                query_expansion_mode="none",
                query_rewrite_backend="rules",
            ),
        )
        self.assertIn(
            "DMV renewal process",
            build_retrieval_query(
                case,
                "recent_2_turns_plus_query",
                domain="dmv",
                query_expansion_mode="none",
                query_rewrite_backend="rules",
            ),
        )
        self.assertEqual(case["query"], "What about that?")

    def test_smoke_ablation_writes_formal_report(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp = Path(tmpdir)
            o04_examples = tmp / "o04_examples.jsonl"
            o04_examples.write_text(
                json.dumps({"case_id": "missing", "failure_buckets": ["history_required_miss"]}) + "\n",
                encoding="utf-8",
            )
            report = run_retrieval_query_ablation(
                cases_path=REPO_ROOT / "data" / "eval" / "doc2dial_gold_retrieval_validation_v1.jsonl",
                runtime_config_path=REPO_ROOT / "configs" / "runtime" / "doc2dial_aligned.yaml",
                output_dir=tmp / "query_ablation",
                run_id="unit_query_ablation",
                variants=["current_query_only", "last_user_plus_query"],
                o04_examples_path=o04_examples,
                top_k=20,
                limit=8,
            )

        self.assertEqual(report["schema_version"], "eval_report_v1")
        self.assertEqual(report["result_type"], "formal")
        self.assertEqual(report["runtime_profile"], "doc2dial_aligned_retrieval_query_ablation_v1")
        self.assertEqual(report["ingestion"]["ingestion_status"], "ready_for_scorecard_ingestion")
        metric_names = {row["metric_name"] for row in report["metrics"]}
        self.assertIn("current_query_only.oracle_span_hit_at_20", metric_names)
        self.assertIn("last_user_plus_query.routed_runtime_span_hit_at_20", metric_names)
        self.assertIn(
            report["selected_retrieval_query_variant"]["selected_retrieval_query_variant"],
            {"current_query_only", "last_user_plus_query"},
        )


if __name__ == "__main__":
    unittest.main()
