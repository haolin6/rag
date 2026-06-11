from __future__ import annotations

import re
from dataclasses import dataclass

from src.runtime.types import Citation, RetrievalHit


@dataclass(frozen=True)
class GroundingResult:
    supported: bool
    has_citations: bool
    has_citation_markers: bool
    overlap_count: int
    reason: str

    def to_dict(self) -> dict[str, object]:
        return {
            "supported": self.supported,
            "has_citations": self.has_citations,
            "has_citation_markers": self.has_citation_markers,
            "overlap_count": self.overlap_count,
            "reason": self.reason,
        }


def has_citation_marker(answer: str) -> bool:
    return bool(re.search(r"\[[0-9]+\]", answer))


def ensure_citation_markers(answer: str, hits: list[RetrievalHit]) -> str:
    if not hits or has_citation_marker(answer):
        return answer
    labels = "；".join(
        f"[{index}] {hit.title}" for index, hit in enumerate(hits[:3], start=1)
    )
    return f"{answer.rstrip()} 引用来源：{labels}。"


def _normalize(text: str) -> str:
    return re.sub(r"\s+", " ", text.lower()).strip()


def _evidence_terms(text: str) -> set[str]:
    terms = set(re.findall(r"[a-z0-9][a-z0-9\-]{2,}", text.lower()))
    for sequence in re.findall(r"[\u4e00-\u9fff]{2,}", text):
        if len(sequence) <= 6:
            terms.add(sequence)
            continue
        for index in range(0, len(sequence) - 1, 2):
            terms.add(sequence[index : index + 4])
    return terms


def verify_answer_grounding(
    answer: str,
    citations: tuple[Citation, ...],
    hits: list[RetrievalHit],
) -> GroundingResult:
    has_citations = bool(citations)
    has_markers = has_citation_marker(answer)
    if not has_citations:
        return GroundingResult(
            supported=False,
            has_citations=False,
            has_citation_markers=has_markers,
            overlap_count=0,
            reason="missing_citations",
        )
    if not has_markers:
        return GroundingResult(
            supported=False,
            has_citations=True,
            has_citation_markers=False,
            overlap_count=0,
            reason="missing_inline_citation_markers",
        )

    answer_body = _normalize(answer.split("引用来源", 1)[0])
    evidence_text = _normalize(
        " ".join(f"{hit.title} {hit.content} {hit.source}" for hit in hits)
    )
    if not evidence_text:
        return GroundingResult(
            supported=False,
            has_citations=True,
            has_citation_markers=True,
            overlap_count=0,
            reason="missing_evidence_text",
        )

    evidence_terms = _evidence_terms(evidence_text)
    answer_terms = _evidence_terms(answer_body)
    overlap_count = len(evidence_terms.intersection(answer_terms))
    copied_evidence_sentence = any(
        len(_normalize(hit.content)) >= 24 and _normalize(hit.content)[:40] in answer_body
        for hit in hits[:3]
    )
    supported = copied_evidence_sentence or overlap_count >= 2
    return GroundingResult(
        supported=supported,
        has_citations=True,
        has_citation_markers=True,
        overlap_count=overlap_count,
        reason="supported_by_cited_evidence" if supported else "low_answer_evidence_overlap",
    )
