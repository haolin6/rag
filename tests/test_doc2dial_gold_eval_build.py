from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from src.eval.doc2dial_gold_utils import extract_gold_eval_cases


def _write_json(path: Path, payload: dict) -> None:
    path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")


class Doc2DialGoldEvalBuildTest(unittest.TestCase):
    def test_extracts_gold_spans_from_synthetic_dialogue(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            doc_path = root / "doc.json"
            dial_path = root / "dial.json"
            _write_json(
                doc_path,
                {
                    "doc_data": {
                        "ssa": {
                            "doc-1": {
                                "doc_id": "doc-1",
                                "title": "Benefits",
                                "spans": {
                                    "1": {"id_sp": "1", "tag": "h2", "start_sp": 0, "text_sp": "Title"},
                                    "2": {"id_sp": "2", "tag": "u", "start_sp": 10, "text_sp": "You can apply online."},
                                },
                            }
                        }
                    }
                },
            )
            _write_json(
                dial_path,
                {
                    "dial_data": {
                        "ssa": {
                            "doc-1": [
                                {
                                    "dial_id": "dial-1",
                                    "doc_id": "doc-1",
                                    "domain": "ssa",
                                    "turns": [
                                        {
                                            "turn_id": 1,
                                            "role": "user",
                                            "da": "query_solution",
                                            "utterance": "How can I apply for benefits online?",
                                            "references": [{"sp_id": "2", "label": "solution"}],
                                        }
                                    ],
                                }
                            ]
                        }
                    }
                },
            )

            main_cases, context_cases, audit = extract_gold_eval_cases(
                doc_json=doc_path,
                dial_json=dial_path,
                domains=("ssa",),
                split="validation",
                da_filter="query_solution",
            )

        self.assertEqual(len(main_cases), 1)
        self.assertEqual(context_cases, [])
        self.assertEqual(main_cases[0]["gold_spans"], ["2"])
        self.assertEqual(main_cases[0]["gold_source"], "doc2dial.references.sp_id")
        self.assertEqual(audit["kept_main_eval_count"], 1)

    def test_rejects_cases_with_missing_doc_or_span(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            doc_path = root / "doc.json"
            dial_path = root / "dial.json"
            _write_json(
                doc_path,
                {
                    "doc_data": {
                        "ssa": {
                            "doc-1": {
                                "doc_id": "doc-1",
                                "title": "Benefits",
                                "spans": {"2": {"id_sp": "2", "tag": "u", "start_sp": 0, "text_sp": "Apply online."}},
                            }
                        }
                    }
                },
            )
            _write_json(
                dial_path,
                {
                    "dial_data": {
                        "ssa": {
                            "doc-1": [
                                {
                                    "dial_id": "dial-1",
                                    "doc_id": "doc-1",
                                    "domain": "ssa",
                                    "turns": [
                                        {
                                            "turn_id": 1,
                                            "role": "user",
                                            "da": "query_solution",
                                            "utterance": "How can I apply online?",
                                            "references": [{"sp_id": "404", "label": "solution"}],
                                        }
                                    ],
                                }
                            ],
                            "missing-doc": [
                                {
                                    "dial_id": "dial-2",
                                    "doc_id": "missing-doc",
                                    "domain": "ssa",
                                    "turns": [
                                        {
                                            "turn_id": 1,
                                            "role": "user",
                                            "da": "query_solution",
                                            "utterance": "How can I apply by phone?",
                                            "references": [{"sp_id": "2", "label": "solution"}],
                                        }
                                    ],
                                }
                            ],
                        }
                    }
                },
            )

            main_cases, _, audit = extract_gold_eval_cases(
                doc_json=doc_path,
                dial_json=dial_path,
                domains=("ssa",),
                split="validation",
                da_filter="query_solution",
            )

        self.assertEqual(main_cases, [])
        self.assertEqual(audit["dropped_missing_span_count"], 1)
        self.assertEqual(audit["dropped_missing_doc_count"], 1)
        reasons = {row["reason"] for row in audit["dropped_cases"]}
        self.assertIn("missing_doc", reasons)
        self.assertTrue(any(reason.startswith("missing_span") for reason in reasons))


if __name__ == "__main__":
    unittest.main()
