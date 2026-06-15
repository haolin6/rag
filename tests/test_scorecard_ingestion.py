from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from src.eval.scorecard_ingestion import build_manifest, validate_report


def _write_report(path: Path, *, result_type: str = "formal") -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "schema_version": "eval_report_v1",
        "run_id": "unit_run",
        "result_type": result_type,
        "track": "doc2dial_aligned_runtime",
        "domain_set_id": "doc2dial_aligned_v1",
        "runtime_profile": "unit_profile",
        "domain_config_dir": "not_applicable",
        "case_set_id": "unit_cases",
        "case_source_path": "data/eval/unit.jsonl",
        "prediction_path": "reports/unit/predictions.jsonl",
        "score_path": "reports/unit/scores.jsonl",
        "metrics": [
            {
                "metric_name": "aligned_grounded_correct_rate",
                "metric_type": "gate",
                "gate_status": "pass",
                "owner_layer": "generation",
                "source_path": "reports/unit/details.jsonl",
            }
        ],
        "ingestion": {
            "ingestion_status": "ready_for_scorecard_ingestion",
            "scorecard_namespace": "aligned_main",
            "required_fields_present": True,
            "rejection_reasons": [],
        },
    }
    path.write_text(json.dumps(payload), encoding="utf-8")


class ScorecardIngestionTest(unittest.TestCase):
    def test_formal_aligned_report_is_accepted(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            report_path = Path(tmpdir) / "formal" / "report.json"
            _write_report(report_path)

            result = validate_report(report_path)

        self.assertTrue(result["accepted"])
        self.assertEqual(result["scorecard_namespace"], "aligned_main")

    def test_smoke_path_is_rejected_even_if_result_type_is_formal(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            report_path = Path(tmpdir) / "aligned_runtime_retrieval_v1_smoke" / "report.json"
            _write_report(report_path, result_type="formal")

            result = validate_report(report_path)

        self.assertFalse(result["accepted"])
        self.assertIn("smoke_path_not_promotable", result["rejection_reasons"])

    def test_manifest_separates_accepted_and_rejected_reports(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp = Path(tmpdir)
            formal = tmp / "formal" / "report.json"
            smoke = tmp / "smoke" / "report.json"
            _write_report(formal)
            _write_report(smoke)

            manifest = build_manifest([formal, smoke])

        self.assertEqual(manifest["accepted_report_count"], 1)
        self.assertEqual(manifest["rejected_report_count"], 1)
        self.assertTrue(manifest["details_are_not_ingested"])
        self.assertTrue(manifest["cases_are_not_ingested"])


if __name__ == "__main__":
    unittest.main()
