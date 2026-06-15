from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from src.eval.hybrid_rerank_final_gate_runner import run_hybrid_rerank_final_gate
from src.runtime.config_loader import REPO_ROOT


class HybridRerankFinalGateRunnerTest(unittest.TestCase):
    def test_smoke_final_gate_writes_formal_final_report(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp = Path(tmpdir)
            report = run_hybrid_rerank_final_gate(
                cases_path=REPO_ROOT / "data" / "eval" / "doc2dial_gold_retrieval_validation_v1.jsonl",
                base_runtime_path=REPO_ROOT / "configs" / "runtime" / "doc2dial_aligned.yaml",
                opt_router_runtime_path=REPO_ROOT / "configs" / "runtime" / "doc2dial_aligned.yaml",
                output_dir=tmp / "gate",
                final_dir=tmp / "final",
                run_id="unit_o08",
                variants=["baseline_router_baseline_retriever", "optimized_router_baseline_retriever"],
                limit=8,
            )

        self.assertEqual(report["schema_version"], "eval_report_v1")
        self.assertEqual(report["result_type"], "formal")
        self.assertEqual(report["runtime_profile"], "doc2dial_aligned_final_router_retrieval_v1")
        self.assertEqual(report["ingestion"]["ingestion_status"], "ready_for_scorecard_ingestion")
        selected = report["selected_final_profile"]
        self.assertIn("selected_router", selected)
        metric_names = {row["metric_name"] for row in report["metrics"]}
        self.assertTrue(any(name.endswith(".aligned_runtime_span_hit_at_20") for name in metric_names))


if __name__ == "__main__":
    unittest.main()
