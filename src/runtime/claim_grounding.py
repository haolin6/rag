from __future__ import annotations

import re
import time
from dataclasses import dataclass, field
from typing import Any


POLICY_KEYWORDS = {
    "medicare",
    "part",
    "penalty",
    "premium",
    "enrollment",
    "coverage",
    "special enrollment period",
    "irs",
    "tax",
    "payment plan",
    "installment agreement",
    "extension",
    "filing",
    "ssa",
    "social security",
    "retirement",
    "benefit",
    "benefits",
    "ssi",
    "income",
    "resources",
    "student aid",
    "fafsa",
    "tpd",
    "discharge",
    "loan",
    "loans",
    "teach grant",
    "eligible",
    "eligibility",
    "noncitizen",
}

CONDITION_KEYWORDS = {
    "if",
    "unless",
    "only",
    "provided",
    "eligible",
    "eligibility",
    "condition",
    "conditions",
    "special enrollment period",
    "income",
    "resources",
    "low income",
    "total and permanent disability",
    "va disability",
    "medical professional",
    "required returns",
}

BROAD_CLAIM_MARKERS = {
    "all",
    "anyone",
    "everyone",
    "always",
    "will",
    "can",
    "available",
    "eligible",
    "provides",
    "applies",
    "guaranteed",
}

REPAIRABLE_STATUSES = {
    "partially_supported",
    "unsupported",
    "contradicted",
    "not_verifiable",
}

UNRESOLVED_STATUSES = {
    "unsupported",
    "contradicted",
    "not_verifiable",
}

STOPWORDS = {
    "the",
    "and",
    "for",
    "with",
    "that",
    "this",
    "from",
    "into",
    "your",
    "you",
    "are",
    "can",
    "will",
    "may",
    "must",
    "has",
    "have",
    "not",
    "but",
    "only",
    "also",
    "about",
    "usually",
    "generally",
    "because",
    "claim",
    "evidence",
}

ABBREVIATION_PLACEHOLDERS = {
    "U.S.": "US_ABBR",
    "U.K.": "UK_ABBR",
    "e.g.": "EG_ABBR",
    "i.e.": "IE_ABBR",
}


@dataclass(frozen=True)
class EvidenceItem:
    chunk_id: str
    title: str = ""
    source: str = ""
    content: str = ""
    snippet: str = ""

    @classmethod
    def from_dict(cls, payload: dict[str, Any]) -> "EvidenceItem":
        return cls(
            chunk_id=str(payload.get("chunk_id", "")),
            title=str(payload.get("title", "")),
            source=str(payload.get("source", "")),
            content=str(payload.get("content", "") or payload.get("snippet", "")),
            snippet=str(payload.get("snippet", "")),
        )

    def text(self) -> str:
        return " ".join(part for part in (self.title, self.source, self.content, self.snippet) if part)

    def to_dict(self) -> dict[str, str]:
        return {
            "chunk_id": self.chunk_id,
            "title": self.title,
            "source": self.source,
            "content": self.content,
            "snippet": self.snippet,
        }


@dataclass(frozen=True)
class PolicyClaim:
    claim_id: str
    text: str
    citation_markers: tuple[str, ...]
    is_policy_claim: bool
    risk_level: str = "medium"

    def to_dict(self) -> dict[str, Any]:
        return {
            "claim_id": self.claim_id,
            "text": self.text,
            "citation_markers": list(self.citation_markers),
            "is_policy_claim": self.is_policy_claim,
            "risk_level": self.risk_level,
        }


@dataclass(frozen=True)
class CitationMapping:
    marker: str
    citation_index: int | None
    chunk_id: str
    mapping_status: str
    reason: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "marker": self.marker,
            "citation_index": self.citation_index,
            "chunk_id": self.chunk_id,
            "mapping_status": self.mapping_status,
            "reason": self.reason,
        }


@dataclass(frozen=True)
class ClaimVerdict:
    claim_id: str
    support_status: str
    confidence: float
    supporting_evidence_ids: tuple[str, ...] = ()
    reason: str = ""
    verifier_backend: str = "rules"
    latency_ms: float = 0.0

    def to_dict(self) -> dict[str, Any]:
        return {
            "claim_id": self.claim_id,
            "support_status": self.support_status,
            "confidence": round(self.confidence, 4),
            "supporting_evidence_ids": list(self.supporting_evidence_ids),
            "reason": self.reason,
            "verifier_backend": self.verifier_backend,
            "latency_ms": round(self.latency_ms, 4),
        }


@dataclass(frozen=True)
class ClaimRepairAction:
    claim_id: str
    action: str
    before_text: str
    after_text: str
    status_before: str
    reason: str
    evidence_ids: tuple[str, ...] = ()

    def to_dict(self) -> dict[str, Any]:
        return {
            "claim_id": self.claim_id,
            "action": self.action,
            "before_text": self.before_text,
            "after_text": self.after_text,
            "status_before": self.status_before,
            "reason": self.reason,
            "evidence_ids": list(self.evidence_ids),
        }


@dataclass(frozen=True)
class ClaimGroundingResult:
    mode: str
    answer_changed: bool
    final_answer: str
    initial_claims: tuple[PolicyClaim, ...] = ()
    initial_mappings: tuple[CitationMapping, ...] = ()
    initial_verdicts: tuple[ClaimVerdict, ...] = ()
    claims: tuple[PolicyClaim, ...] = ()
    mappings: tuple[CitationMapping, ...] = ()
    verdicts: tuple[ClaimVerdict, ...] = ()
    repair_actions: tuple[ClaimRepairAction, ...] = ()
    strict_refusal: bool = False
    trace: tuple[dict[str, Any], ...] = field(default_factory=tuple)

    def to_dict(self) -> dict[str, Any]:
        return {
            "mode": self.mode,
            "answer_changed": self.answer_changed,
            "final_answer": self.final_answer,
            "initial_claims": [claim.to_dict() for claim in self.initial_claims],
            "initial_mappings": [mapping.to_dict() for mapping in self.initial_mappings],
            "initial_verdicts": [verdict.to_dict() for verdict in self.initial_verdicts],
            "claims": [claim.to_dict() for claim in self.claims],
            "mappings": [mapping.to_dict() for mapping in self.mappings],
            "verdicts": [verdict.to_dict() for verdict in self.verdicts],
            "repair_actions": [action.to_dict() for action in self.repair_actions],
            "strict_refusal": self.strict_refusal,
            "trace": list(self.trace),
        }


def _normalize(text: str) -> str:
    return re.sub(r"\s+", " ", text.lower()).strip()


def _tokens(text: str) -> set[str]:
    return {
        token
        for token in re.findall(r"[a-z0-9]+(?:[-'][a-z0-9]+)?", text.lower())
        if len(token) >= 3 and token not in STOPWORDS
    }


def _numbers(text: str) -> set[str]:
    text = re.sub(r"\[[0-9]+\]", " ", text)
    values: set[str] = set()
    for match in re.findall(r"\$?\d[\d,]*(?:\.\d+)?%?", text):
        values.add(match.replace(",", "").replace("$", "").strip())
    return values


def _markers(text: str) -> tuple[str, ...]:
    return tuple(re.findall(r"\[[0-9]+\]", text))


def _split_sentences(text: str) -> list[str]:
    protected = text.strip()
    for abbreviation, placeholder in ABBREVIATION_PLACEHOLDERS.items():
        protected = protected.replace(abbreviation, placeholder)
    sentences: list[str] = []
    for item in re.split(r"(?<=[.!?])\s+|\n+", protected):
        sentence = item.strip()
        if not sentence:
            continue
        for abbreviation, placeholder in ABBREVIATION_PLACEHOLDERS.items():
            sentence = sentence.replace(placeholder, abbreviation)
        sentences.append(sentence)
    return sentences


def _is_policy_claim(text: str) -> bool:
    lowered = _normalize(text)
    if any(keyword in lowered for keyword in POLICY_KEYWORDS):
        return True
    return bool(_numbers(text)) and any(
        marker in lowered for marker in ("month", "year", "day", "fee", "tax", "age", "percent")
    )


def _risk_level(text: str) -> str:
    lowered = _normalize(text)
    if any(
        marker in lowered
        for marker in ("penalty", "tax", "irs", "medicare", "ssi", "loan", "student aid", "fafsa", "eligibility")
    ):
        return "high"
    if _numbers(text):
        return "medium"
    return "low"


def extract_policy_claims(answer: str) -> tuple[PolicyClaim, ...]:
    raw_sentences = _split_sentences(answer)
    claims: list[PolicyClaim] = []
    for index, sentence in enumerate(raw_sentences, start=1):
        claims.append(
            PolicyClaim(
                claim_id=f"c{index}",
                text=sentence,
                citation_markers=_markers(sentence),
                is_policy_claim=_is_policy_claim(sentence),
                risk_level=_risk_level(sentence),
            )
        )
    return tuple(claims)


def map_claim_evidence(
    claim: PolicyClaim,
    evidence: tuple[EvidenceItem, ...],
) -> tuple[CitationMapping, ...]:
    mappings: list[CitationMapping] = []
    if not claim.citation_markers:
        return (
            CitationMapping(
                marker="",
                citation_index=None,
                chunk_id="",
                mapping_status="failed",
                reason="no_inline_marker_for_policy_claim",
            ),
        )
    for marker in claim.citation_markers:
        number = int(marker.strip("[]"))
        index = number - 1
        if index < 0 or index >= len(evidence):
            mappings.append(
                CitationMapping(
                    marker=marker,
                    citation_index=index,
                    chunk_id="",
                    mapping_status="failed",
                    reason="marker_out_of_range",
                )
            )
            continue
        mappings.append(
            CitationMapping(
                marker=marker,
                citation_index=index,
                chunk_id=evidence[index].chunk_id,
                mapping_status="mapped",
            )
        )
    return tuple(mappings)


def _has_negation_conflict(claim_text: str, evidence_text: str) -> bool:
    claim = _normalize(claim_text)
    evidence = _normalize(evidence_text)
    claim_says_not_one_time = re.search(r"\bnot\s+(?:a\s+)?one-time\b", claim) is not None
    if "one-time" in claim and not claim_says_not_one_time and (
        "monthly premium" in evidence or "not a one-time" in evidence
    ):
        return True
    if "no penalty" in claim and "penalty" in evidence:
        return True
    if "without penalty" in claim and "penalty" in evidence:
        return True
    if "more time to pay" in claim and "not" in evidence and "payment" in evidence:
        return True
    no_need_to_pay = re.search(
        r"\b(?:do|does)\s+not\s+need\s+to\s+pay\b|\bdon't\s+need\s+to\s+pay\b|\bno\s+need\s+to\s+pay\b",
        claim,
    )
    if no_need_to_pay and any(
        marker in evidence
        for marker in (
            "not an extension to pay",
            "not more time to pay",
            "still due",
            "original filing due date",
            "original due date",
        )
    ):
        return True
    return False


def _has_missing_condition(claim_text: str, evidence_text: str) -> bool:
    claim = _normalize(claim_text)
    evidence = _normalize(evidence_text)
    evidence_has_condition = any(marker in evidence for marker in CONDITION_KEYWORDS)
    claim_has_condition = any(marker in claim for marker in CONDITION_KEYWORDS)
    claim_is_broad = any(marker in claim for marker in BROAD_CLAIM_MARKERS)
    return evidence_has_condition and claim_is_broad and not claim_has_condition


def verify_claim_support(
    claim: PolicyClaim,
    evidence: tuple[EvidenceItem, ...],
    mappings: tuple[CitationMapping, ...],
    *,
    backend: str = "rules",
) -> ClaimVerdict:
    started = time.perf_counter()
    if backend != "rules":
        raise ValueError(f"Unsupported claim verifier backend: {backend}")

    def verdict(status: str, confidence: float, reason: str, ids: tuple[str, ...] = ()) -> ClaimVerdict:
        return ClaimVerdict(
            claim_id=claim.claim_id,
            support_status=status,
            confidence=confidence,
            supporting_evidence_ids=ids,
            reason=reason,
            verifier_backend=backend,
            latency_ms=(time.perf_counter() - started) * 1000.0,
        )

    if not claim.is_policy_claim:
        return verdict("not_a_policy_claim", 1.0, "sentence_does_not_contain_policy_claim")
    if not claim.citation_markers:
        return verdict("not_verifiable", 0.95, "no_inline_marker_for_policy_claim")
    if any(mapping.mapping_status != "mapped" for mapping in mappings):
        reason = ";".join(mapping.reason for mapping in mappings if mapping.reason)
        return verdict("not_verifiable", 0.9, reason or "citation_mapping_failed")

    mapped_ids = tuple(mapping.chunk_id for mapping in mappings if mapping.chunk_id)
    selected = tuple(item for item in evidence if item.chunk_id in set(mapped_ids))
    evidence_text = " ".join(item.text() for item in selected)
    if not evidence_text.strip():
        return verdict("not_verifiable", 0.9, "missing_citations_and_hits")

    claim_tokens = _tokens(claim.text)
    evidence_tokens = _tokens(evidence_text)
    overlap = claim_tokens & evidence_tokens
    coverage = len(overlap) / (len(claim_tokens) or 1)
    if len(overlap) < 2 or coverage < 0.22:
        return verdict("unsupported", 0.82, "low_claim_evidence_overlap", mapped_ids)

    claim_numbers = _numbers(claim.text)
    evidence_numbers = _numbers(evidence_text)
    if claim_numbers and not claim_numbers.issubset(evidence_numbers):
        return verdict("contradicted", 0.88, "numeric_value_not_supported_by_evidence", mapped_ids)
    if _has_negation_conflict(claim.text, evidence_text):
        return verdict("contradicted", 0.9, "claim_contradicts_evidence_condition_or_polarity", mapped_ids)

    if _has_missing_condition(claim.text, evidence_text):
        return verdict("partially_supported", 0.76, "claim_drops_material_condition_from_evidence", mapped_ids)
    return verdict("supported", 0.86, "claim_supported_by_mapped_evidence", mapped_ids)


def _run_claim_verification(
    *,
    answer: str,
    evidence: tuple[EvidenceItem, ...],
    verifier_backend: str,
    stage_name: str,
) -> tuple[tuple[PolicyClaim, ...], tuple[CitationMapping, ...], tuple[ClaimVerdict, ...], tuple[dict[str, Any], ...]]:
    claims = extract_policy_claims(answer)
    mappings: list[CitationMapping] = []
    verdicts: list[ClaimVerdict] = []
    trace: list[dict[str, Any]] = []
    for claim in claims:
        claim_mappings = map_claim_evidence(claim, evidence) if claim.is_policy_claim else ()
        mappings.extend(claim_mappings)
        verdict = verify_claim_support(
            claim,
            evidence,
            claim_mappings,
            backend=verifier_backend,
        )
        verdicts.append(verdict)
        trace.append(
            {
                "stage": stage_name,
                "claim": claim.to_dict(),
                "mappings": [item.to_dict() for item in claim_mappings],
                "verdict": verdict.to_dict(),
            }
        )
    return tuple(claims), tuple(mappings), tuple(verdicts), tuple(trace)


def _evidence_by_id(evidence: tuple[EvidenceItem, ...]) -> dict[str, EvidenceItem]:
    return {item.chunk_id: item for item in evidence}


def _evidence_summary(
    *,
    evidence_ids: tuple[str, ...],
    evidence_lookup: dict[str, EvidenceItem],
    citation_marker: str,
) -> str:
    for evidence_id in evidence_ids:
        item = evidence_lookup.get(evidence_id)
        if item is None:
            continue
        source_text = item.content or item.snippet or item.text()
        sentences = _split_sentences(source_text)
        if not sentences:
            continue
        summary = sentences[0].strip()
        if citation_marker:
            if summary.endswith((".", "!", "?")):
                return f"{summary[:-1]} {citation_marker}{summary[-1]}"
            return f"{summary} {citation_marker}."
        return summary
    return ""


def _repair_answer_from_verdicts(
    *,
    answer: str,
    claims: tuple[PolicyClaim, ...],
    verdicts: tuple[ClaimVerdict, ...],
    evidence: tuple[EvidenceItem, ...],
    mode: str,
    repair_backend: str,
) -> tuple[str, tuple[ClaimRepairAction, ...], bool]:
    if repair_backend != "template":
        raise ValueError(f"Unsupported claim repair backend: {repair_backend}")

    evidence_lookup = _evidence_by_id(evidence)
    verdict_by_id = {verdict.claim_id: verdict for verdict in verdicts}
    repaired_sentences: list[str] = []
    actions: list[ClaimRepairAction] = []
    strict_refusal_needed = False

    for claim in claims:
        verdict = verdict_by_id.get(claim.claim_id)
        if verdict is None or verdict.support_status not in REPAIRABLE_STATUSES:
            repaired_sentences.append(claim.text)
            continue

        evidence_ids = tuple(verdict.supporting_evidence_ids)
        citation_marker = claim.citation_markers[0] if claim.citation_markers else ""
        replacement = ""
        action = "remove_unsupported_claim"
        reason = verdict.reason

        if verdict.support_status in {"contradicted", "partially_supported"}:
            replacement = _evidence_summary(
                evidence_ids=evidence_ids,
                evidence_lookup=evidence_lookup,
                citation_marker=citation_marker,
            )
            if replacement:
                action = "replace_from_evidence"

        if not replacement:
            replacement = "I do not have enough retrieved evidence to support that policy claim."
            if mode == "strict" and claim.risk_level == "high" and verdict.support_status in {"unsupported", "not_verifiable"}:
                strict_refusal_needed = True
                action = "strict_refusal_required"

        actions.append(
            ClaimRepairAction(
                claim_id=claim.claim_id,
                action=action,
                before_text=claim.text,
                after_text=replacement,
                status_before=verdict.support_status,
                reason=reason,
                evidence_ids=evidence_ids,
            )
        )
        repaired_sentences.append(replacement)

    repaired_answer = " ".join(sentence for sentence in repaired_sentences if sentence).strip()
    if strict_refusal_needed:
        repaired_answer = "I can't give a supported policy answer from the retrieved evidence for this request."
    return repaired_answer or answer, tuple(actions), strict_refusal_needed


def audit_claim_grounding(
    *,
    answer: str,
    retrieved_context: list[dict[str, Any]],
    mode: str = "audit_only",
    verifier_backend: str = "rules",
    repair_backend: str = "template",
) -> ClaimGroundingResult:
    if mode not in {"audit_only", "off", "repair", "strict"}:
        raise ValueError("Claim grounding mode must be off, audit_only, repair, or strict.")
    evidence = tuple(EvidenceItem.from_dict(item) for item in retrieved_context)
    trace: list[dict[str, Any]] = [
        {
            "stage": "claim_grounding_start",
            "mode": mode,
            "evidence_count": len(evidence),
        }
    ]
    initial_claims, initial_mappings, initial_verdicts, initial_trace = _run_claim_verification(
        answer=answer,
        evidence=evidence,
        verifier_backend=verifier_backend,
        stage_name="claim_grounding_verify",
    )
    trace[0]["claim_count"] = len(initial_claims)
    trace.extend(initial_trace)
    if mode == "off":
        return ClaimGroundingResult(
            mode=mode,
            answer_changed=False,
            final_answer=answer,
            initial_claims=initial_claims,
            initial_mappings=initial_mappings,
            initial_verdicts=initial_verdicts,
            claims=initial_claims,
            mappings=initial_mappings,
            verdicts=initial_verdicts,
            trace=tuple(trace),
        )

    final_answer = answer
    final_claims = initial_claims
    final_mappings = initial_mappings
    final_verdicts = initial_verdicts
    repair_actions: tuple[ClaimRepairAction, ...] = ()
    strict_refusal = False
    if mode in {"repair", "strict"}:
        final_answer, repair_actions, strict_refusal = _repair_answer_from_verdicts(
            answer=answer,
            claims=initial_claims,
            verdicts=initial_verdicts,
            evidence=evidence,
            mode=mode,
            repair_backend=repair_backend,
        )
        trace.append(
            {
                "stage": "claim_grounding_repair",
                "repair_backend": repair_backend,
                "repair_action_count": len(repair_actions),
                "strict_refusal": strict_refusal,
                "actions": [action.to_dict() for action in repair_actions],
            }
        )
        if final_answer != answer:
            final_claims, final_mappings, final_verdicts, final_trace = _run_claim_verification(
                answer=final_answer,
                evidence=evidence,
                verifier_backend=verifier_backend,
                stage_name="claim_grounding_verify_after_repair",
            )
            trace.extend(final_trace)

    trace.append(
        {
            "stage": "claim_grounding_summary",
            "policy_claim_count": sum(1 for claim in final_claims if claim.is_policy_claim),
            "unsupported_or_unverifiable_count": sum(
                1
                for verdict in final_verdicts
                if verdict.support_status in UNRESOLVED_STATUSES
            ),
            "initial_unsupported_or_unverifiable_count": sum(
                1
                for verdict in initial_verdicts
                if verdict.support_status in UNRESOLVED_STATUSES
            ),
            "repair_action_count": len(repair_actions),
            "strict_refusal": strict_refusal,
            "answer_changed": final_answer != answer,
        }
    )
    return ClaimGroundingResult(
        mode=mode,
        answer_changed=final_answer != answer,
        final_answer=final_answer,
        initial_claims=initial_claims,
        initial_mappings=initial_mappings,
        initial_verdicts=initial_verdicts,
        claims=final_claims,
        mappings=final_mappings,
        verdicts=final_verdicts,
        repair_actions=repair_actions,
        strict_refusal=strict_refusal,
        trace=tuple(trace),
    )
