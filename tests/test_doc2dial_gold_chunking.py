from __future__ import annotations

import unittest

from src.eval.doc2dial_gold_utils import build_gold_chunks_for_doc


class Doc2DialGoldChunkingTest(unittest.TestCase):
    def test_span_atomic_keeps_original_span_ids(self) -> None:
        doc = {
            "doc_id": "doc-1",
            "title": "Sample",
            "spans": {
                "1": {"id_sp": "1", "tag": "h2", "start_sp": 0, "text_sp": "Section", "title": "Section"},
                "2": {"id_sp": "2", "tag": "u", "start_sp": 10, "text_sp": "First evidence span."},
                "3": {"id_sp": "3", "tag": "u", "start_sp": 30, "text_sp": "Second evidence span."},
            },
        }

        rows, audit = build_gold_chunks_for_doc(doc, domain="ssa", variant="span_atomic")

        self.assertEqual([row["span_ids"] for row in rows], [["2"], ["3"]])
        self.assertEqual({row["domain"] for row in rows}, {"ssa"})
        self.assertEqual({row["doc_id"] for row in rows}, {"doc-1"})
        self.assertEqual(audit["non_heading_span_count"], 2)

    def test_section_chunks_do_not_cross_sections_or_docs(self) -> None:
        doc = {
            "doc_id": "doc-1",
            "title": "Sample",
            "spans": {
                "1": {"id_sp": "1", "tag": "h2", "start_sp": 0, "text_sp": "A", "title": "A"},
                "2": {"id_sp": "2", "tag": "u", "start_sp": 10, "text_sp": "Alpha evidence."},
                "3": {"id_sp": "3", "tag": "h2", "start_sp": 30, "text_sp": "B", "title": "B"},
                "4": {"id_sp": "4", "tag": "u", "start_sp": 40, "text_sp": "Beta evidence."},
            },
        }

        rows, _ = build_gold_chunks_for_doc(doc, domain="studentaid", variant="section_small")

        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[0]["section"], "A")
        self.assertEqual(rows[0]["span_ids"], ["2"])
        self.assertEqual(rows[1]["section"], "B")
        self.assertEqual(rows[1]["span_ids"], ["4"])
        self.assertEqual({row["domain"] for row in rows}, {"studentaid"})
        self.assertEqual({row["doc_id"] for row in rows}, {"doc-1"})


if __name__ == "__main__":
    unittest.main()
