from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from src.eval.search_text_field_ablation_runner import run_search_text_field_ablation, transform_chunk_row
from src.runtime.config_loader import REPO_ROOT


class SearchTextFieldAblationRunnerTest(unittest.TestCase):
    def test_transform_preserves_gold_identity_fields(self) -> None:
        row = {
            "chunk_id": "chunk-1",
            "domain": "dmv",
            "doc_id": "doc-1",
            "title": "Title",
            "section": "Section",
            "source": "source",
            "content": "Body",
            "span_ids": ["1", "2"],
            "tags": ["tag"],
        }

        transformed = transform_chunk_row(row, "metadata_augmented")

        self.assertEqual(transformed["chunk_id"], row["chunk_id"])
        self.assertEqual(transformed["doc_id"], row["doc_id"])
        self.assertEqual(transformed["span_ids"], row["span_ids"])
        self.assertIn("doc-1", transformed["content"])
        self.assertEqual(row["content"], "Body")

    def test_smoke_ablation_writes_formal_report(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp = Path(tmpdir)
            report = run_search_text_field_ablation(
                cases_path=REPO_ROOT / "data" / "eval" / "doc2dial_gold_retrieval_validation_v1.jsonl",
                runtime_config_path=REPO_ROOT / "configs" / "runtime" / "doc2dial_aligned.yaml",
                output_dir=tmp / "search_text",
                run_id="unit_search_text",
                variants=["baseline_search_text", "title_heading_augmented"],
                o04_examples_path=tmp / "missing_o04_examples.jsonl",
                top_k=20,
                limit=8,
            )

        self.assertEqual(report["schema_version"], "eval_report_v1")
        self.assertEqual(report["result_type"], "formal")
        self.assertEqual(report["runtime_profile"], "doc2dial_aligned_search_text_field_ablation_v1")
        metric_names = {row["metric_name"] for row in report["metrics"]}
        self.assertIn("baseline_search_text.oracle_span_hit_at_20", metric_names)
        self.assertIn("title_heading_augmented.aligned_runtime_span_hit_at_20", metric_names)
        self.assertEqual(report["ingestion"]["ingestion_status"], "ready_for_scorecard_ingestion")


if __name__ == "__main__":
    unittest.main()
