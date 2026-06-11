import unittest

from scripts.build_doc2dial_semantic_chunks import chunk_doc2dial_document
from scripts.postprocess_semantic_chunks import classify_chunk
from src.eval.retrieval_semantic_eval_runner import hit_matches
from src.rag.chunking import ChunkingConfig, SourceDocument, chunk_document


class SemanticChunkingTest(unittest.TestCase):
    def test_markdown_chunking_keeps_short_section_together(self) -> None:
        document = SourceDocument(
            doc_id="medicare-test",
            domain="medicare",
            title="Medicare Enrollment",
            source="local",
            text=(
                "# Part B late enrollment penalty\n"
                "If you do not sign up for Part B when first eligible, "
                "you may have to pay a late enrollment penalty.\n\n"
                "The penalty is usually added to the monthly premium."
            ),
        )

        rows = chunk_document(
            document,
            ChunkingConfig(max_tokens=80, overlap_tokens=10, chunk_version="test"),
        )

        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["section"], "Part B late enrollment penalty")
        self.assertIn("late enrollment penalty", rows[0]["content"])
        self.assertIn("monthly premium", rows[0]["content"])

    def test_doc2dial_chunking_uses_heading_as_section(self) -> None:
        doc = {
            "doc_id": "Sample StudentAid",
            "title": "Sample StudentAid",
            "spans": {
                "1": {
                    "id_sp": "1",
                    "tag": "h2",
                    "start_sp": 0,
                    "text_sp": "What is Income-Driven Repayment?",
                    "title": "What is Income-Driven Repayment?",
                },
                "2": {
                    "id_sp": "2",
                    "tag": "u",
                    "start_sp": 40,
                    "text_sp": "IDR plans can lower monthly student loan payments.",
                },
                "3": {
                    "id_sp": "3",
                    "tag": "u",
                    "start_sp": 100,
                    "text_sp": "Borrowers may need to recertify income annually.",
                },
            },
        }

        rows = chunk_doc2dial_document(
            doc,
            domain="studentaid",
            config=ChunkingConfig(max_tokens=80, overlap_tokens=10, chunk_version="test"),
            source_prefix="",
        )

        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["section"], "What is Income-Driven Repayment?")
        self.assertEqual(rows[0]["span_ids"], ["2", "3"])
        self.assertIn("recertify income", rows[0]["content"])

    def test_semantic_anchor_matcher_checks_chunk_metadata(self) -> None:
        case = {
            "expected_doc_title_contains_any": ["Income-Driven"],
            "expected_section_contains_any": ["What is Income-Driven Repayment"],
            "expected_span_ids_any": ["2", "3"],
            "expected_keywords_all": ["monthly payment", "IDR"],
        }
        hit = {
            "title": "Apply for Income-Driven Student Loan Repayment",
            "section": "What is Income-Driven Repayment?",
            "span_ids": ["2", "4"],
            "content": "IDR plans can lower your monthly payment amount.",
        }

        self.assertTrue(all(hit_matches(case, hit).values()))

    def test_postprocess_drops_navigation_and_question_only_chunks(self) -> None:
        self.assertEqual(
            classify_chunk({"content": "LOG IN TO START", "token_count_estimate": 4}),
            ("drop", "navigation_only"),
        )
        self.assertEqual(
            classify_chunk(
                {
                    "section": "FAQs",
                    "content": "How do I sign up for Medicare?",
                    "token_count_estimate": 7,
                }
            ),
            ("drop", "question_only"),
        )
        self.assertEqual(
            classify_chunk(
                {
                    "section": "What do I need?",
                    "content": "Verified FSA ID",
                    "token_count_estimate": 3,
                }
            ),
            ("keep", "short_kept"),
        )
        self.assertEqual(
            classify_chunk(
                {
                    "section": "Finding your loan servicer(s)",
                    "content": 'Type :\n\n" Who is my servicer?\n\n"',
                    "token_count_estimate": 6,
                }
            ),
            ("drop", "question_only"),
        )


if __name__ == "__main__":
    unittest.main()
