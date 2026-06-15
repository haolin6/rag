from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from src.eval.aligned_router_eval_dataset import build_router_cases
from src.eval.router_input_ablation_runner import build_router_input, run_router_input_ablation


class RouterInputAblationRunnerTest(unittest.TestCase):
    def test_router_input_variants_do_not_write_back_to_case(self) -> None:
        case = {
            "query": "what about that?",
            "dialog_history": [
                "user: I need a driver license",
                "agent: Is it from another state?",
                "user: yes, from another state",
                "agent: You may need DMV documents.",
            ],
        }

        self.assertIn("agent: You may need DMV documents.", build_router_input(case, "current_runtime_input"))
        self.assertEqual(build_router_input(case, "query_only"), "what about that?")
        self.assertIn("user: yes, from another state", build_router_input(case, "last_user_plus_query"))
        self.assertIn("agent: You may need DMV documents.", build_router_input(case, "recent_4_messages_plus_query"))
        self.assertEqual(case["query"], "what about that?")

    def test_smoke_ablation_writes_formal_aggregate_report(self) -> None:
        cases, _, _ = build_router_cases(profile="smoke")
        runtime_config = {
            "domain_config_dir": "configs/domains_doc2dial_runtime",
            "embedding_backend": "tfidf",
            "router_backend": "keyword_tfidf",
            "router_embedding_backend": "tfidf",
            "router_confidence_threshold": 0.35,
            "query_expansion_mode": "none",
            "query_rewrite_backend": "rules",
            "rerank_backend": "none",
            "agent_backend": "native",
            "response_mode": "template",
            "model_path": "",
            "sentence_transformer_model": "",
            "cross_encoder_model": "",
        }
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp = Path(tmpdir)
            cases_path = tmp / "cases.jsonl"
            runtime_config_path = tmp / "runtime.yaml"
            with cases_path.open("w", encoding="utf-8") as handle:
                for row in cases:
                    handle.write(json.dumps(row, ensure_ascii=False) + "\n")
            runtime_config_path.write_text(
                "\n".join(f"{key}: {json.dumps(value)}" for key, value in runtime_config.items()),
                encoding="utf-8",
            )

            report = run_router_input_ablation(
                cases_path=cases_path,
                runtime_config_path=runtime_config_path,
                output_dir=tmp / "ablation",
                run_id="unit_router_input_ablation",
                variants=["current_runtime_input", "query_only", "last_user_plus_query"],
                validation_profile="smoke",
            )

        self.assertEqual(report["schema_version"], "eval_report_v1")
        self.assertEqual(report["result_type"], "formal")
        self.assertEqual(report["runtime_profile"], "doc2dial_aligned_router_input_ablation_v1")
        metric_names = {row["metric_name"] for row in report["metrics"]}
        self.assertIn("current_runtime_input.aligned_domain_accuracy", metric_names)
        self.assertIn("query_only.aligned_domain_accuracy", metric_names)
        self.assertIn("last_user_plus_query.aligned_context_domain_accuracy", metric_names)
        self.assertEqual(report["ingestion"]["ingestion_status"], "ready_for_scorecard_ingestion")


if __name__ == "__main__":
    unittest.main()
