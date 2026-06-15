from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

import yaml

from src.eval.chunk_index_candidate_depth_ablation_runner import (
    prepare_depth_runtime_config,
    run_chunk_index_candidate_depth_ablation,
)
from src.runtime.config_loader import REPO_ROOT


class ChunkIndexCandidateDepthAblationRunnerTest(unittest.TestCase):
    def test_prepare_depth_config_points_to_candidate_domain_dir(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp = Path(tmpdir)
            runtime_path = prepare_depth_runtime_config(
                variant="tfidf_top50",
                base_runtime_config_path=REPO_ROOT / "configs" / "runtime" / "doc2dial_aligned.yaml",
                output_dir=tmp / "o07",
            )
            payload = yaml.safe_load(runtime_path.read_text(encoding="utf-8"))
            domain_dir = REPO_ROOT / payload["domain_config_dir"]
            dmv_payload = yaml.safe_load((domain_dir / "dmv.yaml").read_text(encoding="utf-8"))

            self.assertEqual(dmv_payload["retrieval_top_k"], 50)
            self.assertIn("chunks_section_small_v1.jsonl", dmv_payload["knowledge_source_paths"][0])

    def test_smoke_ablation_writes_formal_report(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp = Path(tmpdir)
            report = run_chunk_index_candidate_depth_ablation(
                cases_path=REPO_ROOT / "data" / "eval" / "doc2dial_gold_retrieval_validation_v1.jsonl",
                runtime_config_path=REPO_ROOT / "configs" / "runtime" / "doc2dial_aligned.yaml",
                output_dir=tmp / "o07",
                run_id="unit_o07",
                variants=["chunk_current_top20", "tfidf_top50"],
                limit=8,
            )

        self.assertEqual(report["schema_version"], "eval_report_v1")
        self.assertEqual(report["result_type"], "formal")
        self.assertEqual(report["runtime_profile"], "doc2dial_aligned_chunk_index_candidate_depth_ablation_v1")
        metric_names = {row["metric_name"] for row in report["metrics"]}
        self.assertIn("chunk_current_top20.oracle_span_hit_at_k", metric_names)
        self.assertIn("tfidf_top50.routed_span_hit_at_k", metric_names)
        self.assertEqual(report["ingestion"]["ingestion_status"], "ready_for_scorecard_ingestion")


if __name__ == "__main__":
    unittest.main()
