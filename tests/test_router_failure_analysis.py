from __future__ import annotations

import csv
import json
import tempfile
import unittest
from pathlib import Path

from src.eval.router_failure_analysis import build_router_failure_analysis


def _write_jsonl(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as handle:
        for row in rows:
            handle.write(json.dumps(row, ensure_ascii=False) + "\n")


class RouterFailureAnalysisTest(unittest.TestCase):
    def test_outputs_failure_slices_and_examples(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp = Path(tmpdir)
            details = tmp / "details.jsonl"
            runtime_failures = tmp / "runtime_failures.jsonl"
            report = tmp / "report.json"
            output_dir = tmp / "out"
            _write_jsonl(
                details,
                [
                    {
                        "case_id": "ok_1",
                        "case_category": "direct_single_domain",
                        "construction_method": "dataset_native",
                        "expected_domain": "dmv",
                        "predicted_domain": "dmv",
                        "predicted_top2_domains": ["dmv", "ssa"],
                        "should_abstain": False,
                        "domain_ok": True,
                    },
                    {
                        "case_id": "rank_fail",
                        "case_category": "direct_single_domain",
                        "construction_method": "dataset_native",
                        "expected_domain": "ssa",
                        "predicted_domain": "dmv",
                        "predicted_top2_domains": ["dmv", "ssa"],
                        "should_abstain": False,
                        "domain_ok": False,
                    },
                    {
                        "case_id": "fallback_fail",
                        "case_category": "boundary_or_fallback",
                        "boundary_subclass": "out_of_scope",
                        "construction_method": "codex_rubric_authored",
                        "expected_domain": "",
                        "predicted_domain": "va",
                        "predicted_top2_domains": ["va", "dmv"],
                        "should_abstain": True,
                        "domain_ok": False,
                    },
                ],
            )
            _write_jsonl(
                runtime_failures,
                [
                    {
                        "case_id": "r1",
                        "gold_domain": "ssa",
                        "predicted_domain": "dmv",
                        "primary_failure_layer": "router",
                    },
                    {
                        "case_id": "r2",
                        "gold_domain": "dmv",
                        "predicted_domain": "dmv",
                        "primary_failure_layer": "retriever",
                    },
                ],
            )
            report.write_text(
                json.dumps(
                    {
                        "metrics": [
                            {"metric_name": "aligned_domain_accuracy", "value": 0.5},
                            {"metric_name": "aligned_top2_recall", "value": 0.75},
                        ]
                    }
                ),
                encoding="utf-8",
            )

            summary = build_router_failure_analysis(
                details_path=details,
                runtime_failure_path=runtime_failures,
                router_report_path=report,
                output_dir=output_dir,
            )

            self.assertEqual(summary.total_cases, 3)
            self.assertEqual(summary.failure_cases, 2)
            self.assertEqual(summary.runtime_router_failures, 1)
            examples = [
                json.loads(line)
                for line in (output_dir / "router_failure_examples.jsonl")
                .read_text(encoding="utf-8")
                .splitlines()
            ]
            tags = {row["failure_tag"] for row in examples}
            self.assertIn("direct_single_domain.gold_in_top2_but_not_top1_or_abstained", tags)
            self.assertIn("boundary_missed_fallback.out_of_scope", tags)
            slices = list(
                csv.DictReader(
                    (output_dir / "router_failure_slices.csv").open(encoding="utf-8")
                )
            )
            self.assertTrue(any(row["slice_type"] == "case_category" for row in slices))
            self.assertTrue((output_dir / "report.md").exists())


if __name__ == "__main__":
    unittest.main()
