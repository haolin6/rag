from __future__ import annotations

import unittest

from src.runtime.claim_grounding import (
    EvidenceItem,
    audit_claim_grounding,
    extract_policy_claims,
    map_claim_evidence,
    verify_claim_support,
)
from src.runtime.engine import RoutedAgentEngine
from src.runtime.retrieval_repair import GroundingConfig
from src.runtime.types import AgentRequest


def _evidence(chunk_id: str, content: str, title: str = "Unit evidence") -> EvidenceItem:
    return EvidenceItem(
        chunk_id=chunk_id,
        title=title,
        source="unit",
        content=content,
    )


class ClaimGroundingTest(unittest.TestCase):
    def test_extract_policy_claims_keeps_us_abbreviation_together(self) -> None:
        answer = "Only a U.S. citizen or eligible noncitizen can receive federal student aid [1]."

        claims = extract_policy_claims(answer)

        self.assertEqual(len(claims), 1)
        self.assertEqual(claims[0].citation_markers, ("[1]",))
        self.assertIn("U.S. citizen", claims[0].text)

    def test_missing_citation_is_not_verifiable(self) -> None:
        answer = "You can receive federal student aid as long as you apply."
        result = audit_claim_grounding(
            answer=answer,
            retrieved_context=[
                {
                    "chunk_id": "aid",
                    "content": "Only a U.S. citizen or eligible noncitizen can receive federal student aid.",
                }
            ],
        )

        self.assertEqual(result.verdicts[0].support_status, "not_verifiable")
        self.assertFalse(result.answer_changed)
        self.assertEqual(result.final_answer, answer)

    def test_wrong_citation_low_overlap_is_unsupported_before_numeric_mismatch(self) -> None:
        claim = extract_policy_claims(
            "Social Security retirement benefit amounts usually increase when claiming later between age 62 and 70 [1]."
        )[0]
        evidence = (
            _evidence(
                "ssi",
                "SSI provides monthly payments to people with disability, blindness, or age 65+ who have very little income and resources.",
                title="SSI low income and limited resources",
            ),
        )

        verdict = verify_claim_support(claim, evidence, map_claim_evidence(claim, evidence))

        self.assertEqual(verdict.support_status, "unsupported")
        self.assertEqual(verdict.reason, "low_claim_evidence_overlap")

    def test_numeric_mismatch_is_contradicted_when_same_topic(self) -> None:
        claim = extract_policy_claims("Part B late enrollment penalty is usually 20% for each full 12 months [1].")[0]
        evidence = (
            _evidence(
                "part_b",
                "Part B late enrollment penalty is usually 10% for each full 12 months.",
            ),
        )

        verdict = verify_claim_support(claim, evidence, map_claim_evidence(claim, evidence))

        self.assertEqual(verdict.support_status, "contradicted")
        self.assertEqual(verdict.reason, "numeric_value_not_supported_by_evidence")

    def test_negation_conflict_catches_extension_to_file_payment_overclaim(self) -> None:
        claim = extract_policy_claims(
            "An IRS extension to file means you do not need to pay by the original due date [1]."
        )[0]
        evidence = (
            _evidence(
                "irs_extension",
                "An extension to file is not an extension to pay; tax due is usually still due by the original filing due date.",
            ),
        )

        verdict = verify_claim_support(claim, evidence, map_claim_evidence(claim, evidence))

        self.assertEqual(verdict.support_status, "contradicted")
        self.assertEqual(verdict.reason, "claim_contradicts_evidence_condition_or_polarity")

    def test_condition_missing_is_partially_supported(self) -> None:
        claim = extract_policy_claims("SSI provides monthly payments to all people age 65 or older [1].")[0]
        evidence = (
            _evidence(
                "ssi",
                "SSI provides monthly payments to people with disability, blindness, or age 65+ who have very little income and resources.",
            ),
        )

        verdict = verify_claim_support(claim, evidence, map_claim_evidence(claim, evidence))

        self.assertEqual(verdict.support_status, "partially_supported")

    def test_non_policy_sentence_is_not_a_policy_claim(self) -> None:
        result = audit_claim_grounding(
            answer="I can help you review the question.",
            retrieved_context=[],
        )

        self.assertEqual(result.verdicts[0].support_status, "not_a_policy_claim")

    def test_marker_out_of_range_is_not_verifiable(self) -> None:
        claim = extract_policy_claims("Part B late enrollment penalty can be added to the premium [2].")[0]
        evidence = (
            _evidence(
                "part_b",
                "Part B late enrollment penalty can be added to the monthly premium.",
            ),
        )

        verdict = verify_claim_support(claim, evidence, map_claim_evidence(claim, evidence))

        self.assertEqual(verdict.support_status, "not_verifiable")
        self.assertEqual(verdict.reason, "marker_out_of_range")

    def test_repair_mode_rewrites_contradicted_claim_from_existing_evidence(self) -> None:
        result = audit_claim_grounding(
            answer="Part B late enrollment penalty is usually 20% for each full 12 months [1].",
            retrieved_context=[
                {
                    "chunk_id": "part_b",
                    "content": "Part B late enrollment penalty is usually 10% for each full 12 months.",
                }
            ],
            mode="repair",
        )

        self.assertTrue(result.answer_changed)
        self.assertIn("10%", result.final_answer)
        self.assertIn("[1]", result.final_answer)
        self.assertEqual(result.repair_actions[0].action, "replace_from_evidence")
        self.assertEqual(result.verdicts[0].support_status, "supported")

    def test_repair_mode_neutralizes_unsupported_wrong_citation_without_new_retrieval(self) -> None:
        result = audit_claim_grounding(
            answer="FAFSA citizenship status matters because only a U.S. citizen or eligible noncitizen can receive federal student aid [1].",
            retrieved_context=[
                {
                    "chunk_id": "tpd",
                    "content": "TPD discharge can discharge federal student loan repayment obligations for people who meet total and permanent disability conditions.",
                }
            ],
            mode="repair",
        )

        self.assertTrue(result.answer_changed)
        self.assertEqual(result.repair_actions[0].action, "remove_unsupported_claim")
        self.assertEqual(result.repair_actions[0].evidence_ids, ("tpd",))
        self.assertEqual(result.verdicts[0].support_status, "not_a_policy_claim")
        self.assertFalse(result.strict_refusal)

    def test_strict_mode_refuses_unresolved_high_risk_claim(self) -> None:
        result = audit_claim_grounding(
            answer="You can receive federal student aid as long as you apply.",
            retrieved_context=[
                {
                    "chunk_id": "aid",
                    "content": "Only a U.S. citizen or eligible noncitizen can receive federal student aid.",
                }
            ],
            mode="strict",
        )

        self.assertTrue(result.answer_changed)
        self.assertTrue(result.strict_refusal)
        self.assertIn("can't give a supported policy answer", result.final_answer)
        self.assertEqual(result.verdicts[0].support_status, "not_a_policy_claim")

    def test_engine_default_claim_grounding_off_has_no_claim_trace(self) -> None:
        engine = RoutedAgentEngine.from_defaults(
            embedding_backend="tfidf",
            response_mode="template",
            agent_backend="native",
            query_expansion_mode="adaptive",
            rerank_backend="none",
        )

        _, response = engine.run(
            AgentRequest(query="Medicare Part B late enrollment penalty", debug=True),
            mode="direct",
            direct_domain="medicare",
        )

        stages = [item["stage"] for item in response.debug_trace]
        self.assertNotIn("claim_grounding", stages)

    def test_engine_audit_only_appends_claim_trace_without_changing_answer(self) -> None:
        baseline_engine = RoutedAgentEngine.from_defaults(
            embedding_backend="tfidf",
            response_mode="template",
            agent_backend="native",
            query_expansion_mode="adaptive",
            rerank_backend="none",
        )
        audit_engine = RoutedAgentEngine.from_defaults(
            embedding_backend="tfidf",
            response_mode="template",
            agent_backend="native",
            query_expansion_mode="adaptive",
            rerank_backend="none",
            grounding_config=GroundingConfig(claim_level_enabled=True, mode="audit_only"),
        )
        request = AgentRequest(query="Medicare Part B late enrollment penalty", debug=True)

        _, baseline_response = baseline_engine.run(request, mode="direct", direct_domain="medicare")
        _, audit_response = audit_engine.run(request, mode="direct", direct_domain="medicare")

        stages = [item["stage"] for item in audit_response.debug_trace]
        self.assertEqual(audit_response.answer, baseline_response.answer)
        self.assertIn("claim_grounding", stages)


if __name__ == "__main__":
    unittest.main()
