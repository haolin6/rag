from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from src.eval.retrieval_failure_analysis import build_failure_analysis, run_retrieval_failure_analysis


def _write_jsonl(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as handle:
        for row in rows:
            handle.write(json.dumps(row, ensure_ascii=False) + "\n")


class RetrievalFailureAnalysisTest(unittest.TestCase):
    def test_failure_buckets_and_hard_candidates(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp = Path(tmpdir)
            cases = [
                {
                    "id": "c1",
                    "domain": "dmv",
                    "doc_id": "doc-a",
                    "gold_spans": ["1"],
                    "query": "what about that",
                    "dialog_history": ["user: address change"],
                },
                {"id": "c2", "domain": "ssa", "doc_id": "doc-b", "gold_spans": ["2"], "query": "benefits"},
                {"id": "c3", "domain": "va", "doc_id": "doc-c", "gold_spans": ["3"], "query": "dental care"},
                {"id": "c4", "domain": "studentaid", "doc_id": "doc-d", "gold_spans": ["4"], "query": "loan"},
            ]
            cases_path = tmp / "cases.jsonl"
            _write_jsonl(cases_path, cases)

            variant_dirs = {
                "tfidf": tmp / "tfidf",
                "bm25_only": tmp / "bm25_only",
                "dense_only": tmp / "dense_only",
                "hybrid_rrf": tmp / "hybrid_rrf",
                "tfidf_top100": tmp / "tfidf_top100",
            }
            for variant, directory in variant_dirs.items():
                failure_rows = []
                detail_rows = []
                prediction_rows = []
                for case in cases:
                    case_id = case["id"]
                    hit = False
                    if variant == "bm25_only" and case_id == "c1":
                        hit = True
                    if variant in {"dense_only", "hybrid_rrf"} and case_id == "c2":
                        hit = True
                    span_rank = 1 if hit else ""
                    if variant == "tfidf_top100" and case_id == "c3":
                        span_rank = 42
                    failure_rows.append(
                        {
                            "case_id": case_id,
                            "route_correct": True,
                            "routed_hit_at_20": hit,
                            "routed_span_rank": span_rank,
                            "oracle_span_rank": "" if case_id == "c4" else span_rank,
                            "primary_failure_layer": "retriever",
                        }
                    )
                    detail_rows.append(
                        {
                            "case_id": case_id,
                            "route_correct": True,
                            "routed_hit_at_20": hit,
                            "original_query": case["query"],
                            "oracle_doc_rank": 3 if case_id == "c4" else "",
                        }
                    )
                    prediction_rows.append(
                        {
                            "case_id": case_id,
                            "retrieval": {
                                "top_hits": [
                                    {
                                        "doc_id": "top-doc",
                                        "span_ids": ["x"],
                                        "title": "Top Doc",
                                        "section": "Section",
                                        "score": 0.5,
                                    }
                                ]
                            },
                        }
                    )
                _write_jsonl(directory / "failure_attribution.jsonl", failure_rows)
                _write_jsonl(directory / "details.jsonl", detail_rows)
                _write_jsonl(directory / "predictions.jsonl", prediction_rows)

            manifest = build_failure_analysis(
                cases_path=cases_path,
                variant_dirs=variant_dirs,
                output_dir=tmp / "analysis",
                run_id="unit_o04",
                hard_candidates_path=tmp / "hard.jsonl",
            )

            slices = (tmp / "analysis" / "retrieval_failure_slices.csv").read_text(encoding="utf-8")
            self.assertIn("bm25_only_hit", slices)
            self.assertIn("dense_rescue", slices)
            self.assertIn("candidate_depth_miss", slices)
            self.assertIn("metadata_missing_miss", slices)
            hard_rows = [
                json.loads(line)
                for line in (tmp / "hard.jsonl").read_text(encoding="utf-8").splitlines()
                if line.strip()
            ]
            self.assertTrue(hard_rows)
            self.assertTrue(all("training" in row["forbidden_use"] for row in hard_rows))
            self.assertEqual(manifest["tfidf_route_correct_retriever_miss_count"], 4)

    def test_requires_variant_dirs_when_not_running_variants(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp = Path(tmpdir)
            with self.assertRaises(ValueError):
                run_retrieval_failure_analysis(
                    cases_path=tmp / "missing.jsonl",
                    selected_runtime_config_path=tmp / "runtime.yaml",
                    output_dir=tmp / "analysis",
                    run_id="unit_missing",
                    hard_candidates_path=tmp / "hard.jsonl",
                    run_variants=False,
                    variant_dirs=None,
                )


if __name__ == "__main__":
    unittest.main()
