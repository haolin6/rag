from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from src.eval.aligned_router_eval_dataset import build_router_cases
from src.eval.router_tuning_runner import (
    _passes_router_minimum,
    apply_profile_alias_expansion,
    prepare_candidate_config,
    run_router_tuning,
)
from src.runtime.config_loader import REPO_ROOT


class RouterTuningRunnerTest(unittest.TestCase):
    def test_profile_alias_expansion_writes_only_candidate_copy(self) -> None:
        source_dir = REPO_ROOT / "configs" / "domains_doc2dial_runtime"
        original_va = (source_dir / "va.yaml").read_text(encoding="utf-8")

        with tempfile.TemporaryDirectory() as tmpdir:
            tmp = Path(tmpdir)
            runtime_path = tmp / "runtime.yaml"
            runtime_path.write_text(
                "\n".join(
                    [
                        f"domain_config_dir: {json.dumps(str(source_dir))}",
                        "embedding_backend: tfidf",
                        "router_backend: keyword_tfidf",
                        "router_embedding_backend: tfidf",
                        "router_confidence_threshold: 0.35",
                        "query_expansion_mode: none",
                        "query_rewrite_backend: rules",
                        "rerank_backend: none",
                        "agent_backend: native",
                        "response_mode: template",
                        "model_path: \"\"",
                        "sentence_transformer_model: \"\"",
                        "cross_encoder_model: \"\"",
                    ]
                ),
                encoding="utf-8",
            )

            candidate_runtime = prepare_candidate_config(
                candidate="alias_expansion",
                base_runtime_config_path=runtime_path,
                output_dir=tmp / "out",
            )
            candidate_va = candidate_runtime.parent / "domains" / "va.yaml"

            self.assertEqual((source_dir / "va.yaml").read_text(encoding="utf-8"), original_va)
            self.assertIn("VADIP", candidate_va.read_text(encoding="utf-8"))

    def test_alias_expansion_is_idempotent(self) -> None:
        source_dir = REPO_ROOT / "configs" / "domains_doc2dial_runtime"
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp = Path(tmpdir)
            target = tmp / "domains"
            target.mkdir()
            for path in source_dir.glob("*.yaml"):
                (target / path.name).write_text(path.read_text(encoding="utf-8"), encoding="utf-8")

            apply_profile_alias_expansion(target)
            once = (target / "studentaid.yaml").read_text(encoding="utf-8")
            apply_profile_alias_expansion(target)
            twice = (target / "studentaid.yaml").read_text(encoding="utf-8")

            self.assertEqual(once, twice)
            self.assertIn("Loan Simulator", twice)

    def test_router_minimum_gate_blocks_fallback_regression(self) -> None:
        baseline = {
            "router_all_case_accuracy": 0.75,
            "aligned_domain_accuracy": 0.81,
            "aligned_fallback_abstain_rate": 0.38,
            "aligned_boundary_fallback_accuracy": 0.38,
            "aligned_cross_domain_misroute_rate": 0.15,
            "aligned_top2_recall": 0.93,
        }
        candidate = {
            "router_all_case_accuracy": 0.77,
            "aligned_domain_accuracy": 0.90,
            "aligned_fallback_abstain_rate": 0.05,
            "aligned_boundary_fallback_accuracy": 0.05,
            "aligned_cross_domain_misroute_rate": 0.06,
            "aligned_top2_recall": 0.99,
        }

        self.assertFalse(_passes_router_minimum(candidate, baseline))

    def test_smoke_tuning_writes_formal_aggregate_report(self) -> None:
        cases, _, _ = build_router_cases(profile="smoke")
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp = Path(tmpdir)
            cases_path = tmp / "cases.jsonl"
            with cases_path.open("w", encoding="utf-8") as handle:
                for row in cases:
                    handle.write(json.dumps(row, ensure_ascii=False) + "\n")

            report = run_router_tuning(
                router_cases_path=cases_path,
                runtime_config_path=REPO_ROOT / "configs" / "runtime" / "doc2dial_aligned.yaml",
                output_dir=tmp / "router_tuning",
                run_id="unit_router_tuning",
                candidates=["baseline", "alias_expansion"],
                validation_profile="smoke",
                retrieval_cases_path=None,
                regression_candidates_path=tmp / "router_regression_candidates.jsonl",
                failure_examples_path=tmp / "missing_failure_examples.jsonl",
            )

        self.assertEqual(report["schema_version"], "eval_report_v1")
        self.assertEqual(report["result_type"], "formal")
        self.assertEqual(report["runtime_profile"], "doc2dial_aligned_router_tuning_v1")
        self.assertEqual(report["ingestion"]["ingestion_status"], "ready_for_scorecard_ingestion")
        metric_names = {row["metric_name"] for row in report["metrics"]}
        self.assertIn("baseline.aligned_domain_accuracy", metric_names)
        self.assertIn("alias_expansion.aligned_top2_recall", metric_names)
        self.assertEqual(report["selected_router_candidate"]["default_runtime_changed"], False)


if __name__ == "__main__":
    unittest.main()
