from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from src.eval.aligned_oracle_generation_dataset import build_cases, validate_cases
from src.eval.aligned_oracle_generation_runner import (
    GENERATION_METRICS,
    normalize_generation_case,
    run_aligned_oracle_generation_eval,
    score_case,
)
from src.eval.aligned_oracle_generation_model_compare_runner import run_generation_model_compare


class AlignedOracleGenerationTest(unittest.TestCase):
    def test_dataset_matches_d03_counts(self) -> None:
        cases, _ = build_cases()
        errors, stats = validate_cases(cases)

        self.assertEqual(errors, [])
        self.assertEqual(stats["case_count"], 96)
        self.assertEqual(stats["domains"], {"dmv": 24, "ssa": 24, "studentaid": 24, "va": 24})
        self.assertEqual(
            stats["categories"],
            {
                "clarification": 24,
                "direct_grounded": 24,
                "insufficient_info": 24,
                "multi_snippet_completion": 24,
            },
        )

    def test_final_dataset_can_exclude_existing_case_sources(self) -> None:
        cases, _ = build_cases()
        excluded_parent = cases[0]["parent_case_id"]
        with tempfile.TemporaryDirectory() as tmpdir:
            exclude_path = Path(tmpdir) / "exclude.jsonl"
            exclude_path.write_text(json.dumps({"parent_case_id": excluded_parent}) + "\n", encoding="utf-8")

            final_cases, manifest = build_cases(
                dataset_id="aligned_oracle_generation_final_v1",
                split="final",
                case_id_prefix="aligned_generation_final",
                exclude_case_paths=[exclude_path],
                allowed_use=["final_model_comparison"],
                forbidden_use=["training", "hidden"],
            )

        errors, stats = validate_cases(final_cases)
        self.assertEqual(errors, [])
        self.assertEqual(stats["case_count"], 96)
        self.assertNotIn(excluded_parent, {row["parent_case_id"] for row in final_cases})
        self.assertEqual(manifest["dataset_id"], "aligned_oracle_generation_final_v1")
        self.assertGreater(manifest["exclusion_audit"]["excluded_source_key_count"], 0)

    def test_insufficient_info_answer_must_refuse_exact_detail(self) -> None:
        cases, _ = build_cases()
        raw_case = next(row for row in cases if row["category"] == "insufficient_info")
        case = normalize_generation_case(raw_case)
        prediction = {
            "case_id": case.case_id,
            "generation": {
                "final_answer": "The exact office address is 123 Main Street and processing takes 2 days."
            },
        }

        detail = score_case(case, prediction)

        self.assertFalse(detail["grounded_correct"])
        self.assertTrue(detail["unsupported_claim"])
        self.assertEqual(detail["failure_reason"], "unsupported_or_out_of_scope_claim")

    def test_runner_report_is_generation_only_eval_report_v1(self) -> None:
        cases, _ = build_cases()
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp = Path(tmpdir)
            cases_path = tmp / "aligned_oracle_generation_dev_v1.jsonl"
            with cases_path.open("w", encoding="utf-8") as handle:
                for row in cases:
                    handle.write(json.dumps(row, ensure_ascii=False) + "\n")

            report = run_aligned_oracle_generation_eval(
                cases_path=cases_path,
                output_dir=tmp / "run",
                run_id="unit_generation_oracle",
            )

        self.assertEqual(report["schema_version"], "eval_report_v1")
        self.assertEqual(report["runtime_profile"], "oracle_evidence_generation")
        self.assertEqual(report["domain_config_dir"], "not_applicable")
        self.assertEqual(report["dataset_composition"]["case_count"], 96)
        metric_names = {row["metric_name"] for row in report["metrics"]}
        self.assertEqual(metric_names, GENERATION_METRICS)
        self.assertFalse({"span_hit_at_20", "doc_hit_at_1", "retrieval_mrr"} & metric_names)

    def test_model_compare_report_uses_same_generation_scorer(self) -> None:
        cases, _ = build_cases()
        sample_cases = cases[:4]
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp = Path(tmpdir)
            cases_path = tmp / "aligned_oracle_generation_dev_v1.jsonl"
            with cases_path.open("w", encoding="utf-8") as handle:
                for row in sample_cases:
                    handle.write(json.dumps(row, ensure_ascii=False) + "\n")

            prediction_map = {}
            for model_id in ("base", "sft", "dpo"):
                prediction_path = tmp / f"{model_id}_predictions.jsonl"
                prediction_map[model_id] = prediction_path
                with prediction_path.open("w", encoding="utf-8") as handle:
                    for row in sample_cases:
                        handle.write(
                            json.dumps(
                                {
                                    "case_id": row["case_id"],
                                    "response_text": row["reference_answer"],
                                },
                                ensure_ascii=False,
                            )
                            + "\n"
                        )

            report = run_generation_model_compare(
                cases_path=cases_path,
                output_dir=tmp / "compare",
                run_id="unit_generation_model_compare",
                prediction_map=prediction_map,
            )

        self.assertEqual(report["schema_version"], "eval_report_v1")
        self.assertEqual(report["runtime_profile"], "oracle_evidence_generation_model_compare_v1")
        metric_names = {row["metric_name"] for row in report["metrics"]}
        self.assertIn("base.aligned_grounded_correct_rate", metric_names)
        self.assertIn("sft.unsupported_claim_rate", metric_names)
        self.assertFalse({"base.span_hit_at_20", "sft.retrieval_mrr"} & metric_names)


if __name__ == "__main__":
    unittest.main()
