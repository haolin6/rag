from __future__ import annotations

import re
import time
from dataclasses import dataclass, field
from typing import Callable

from src.runtime.query_expansion import QueryRewriteResult, rewrite_query_for_domain
from src.runtime.types import RetrievalHit


CONTEXT_MARKERS = {
    "it",
    "that",
    "this",
    "those",
    "these",
    "they",
    "them",
    "one",
    "ones",
    "there",
    "then",
    "also",
    "what about",
    "how about",
    "and if",
    "does that",
    "do that",
    "这个",
    "那个",
    "这些",
    "那些",
    "它",
    "他们",
    "她们",
    "也",
    "刚才",
    "上面",
    "这种",
    "那种",
}


@dataclass(frozen=True)
class RetrievalRepairConfig:
    enabled: bool = False
    max_retrieval_attempts: int = 3
    query_sufficiency_backend: str = "rules"
    history_resolution_backend: str = "rules"
    contextualize_backend: str = "rules"
    rewrite_backend: str = "rules"
    evidence_check_backend: str = "rules"
    write_attempt_trace: bool = True
    accept_repair_score_delta: float = 0.2


@dataclass(frozen=True)
class GroundingConfig:
    claim_level_enabled: bool = False
    mode: str = "off"
    claim_extraction_backend: str = "rules"
    claim_verifier_backend: str = "rules"
    claim_repair_backend: str = "template"
    max_repair_attempts: int = 1
    high_risk_domains: tuple[str, ...] = ("medicare", "irs")
    high_risk_force_verifier: bool = True


@dataclass(frozen=True)
class QuerySufficiencyResult:
    status: str
    needs_history: bool
    reason: str
    backend: str = "rules"

    def to_dict(self) -> dict[str, object]:
        return {
            "status": self.status,
            "needs_history": self.needs_history,
            "reason": self.reason,
            "backend": self.backend,
        }


@dataclass(frozen=True)
class HistoryResolutionResult:
    status: str
    contextualized_query: str
    used_history_count: int
    reason: str
    backend: str = "rules"

    def to_dict(self) -> dict[str, object]:
        return {
            "status": self.status,
            "contextualized_query": self.contextualized_query,
            "used_history_count": self.used_history_count,
            "reason": self.reason,
            "backend": self.backend,
        }


@dataclass(frozen=True)
class RetrievalAttempt:
    attempt: int
    attempt_type: str
    query: str
    hits: list[RetrievalHit]
    latency_ms: float
    evidence_strong: bool
    reason: str = ""

    def to_trace(self) -> dict[str, object]:
        return {
            "stage": "retrieval_attempt",
            "attempt": self.attempt,
            "attempt_type": self.attempt_type,
            "retrieval_query": self.query,
            "hit_count": len(self.hits),
            "latency_ms": round(self.latency_ms, 4),
            "evidence_strong": self.evidence_strong,
            "reason": self.reason,
            "score_distribution": _score_distribution(self.hits),
            "top_hits": _top_hits_payload(self.hits),
        }


@dataclass(frozen=True)
class RetrievalRepairResult:
    original_query: str
    retrieval_query: str
    hits: list[RetrievalHit]
    query_expansions: tuple[str, ...] = ()
    query_rewrite_result: QueryRewriteResult | None = None
    attempts: tuple[RetrievalAttempt, ...] = ()
    query_sufficiency: QuerySufficiencyResult | None = None
    history_resolution: HistoryResolutionResult | None = None
    contextualized_query: str = ""
    rewritten_query: str = ""
    status: str = "legacy"
    trace: tuple[dict[str, object], ...] = field(default_factory=tuple)

    @property
    def attempt_count(self) -> int:
        return len(self.attempts)


RetrieveFn = Callable[[str], list[RetrievalHit]]


def _tokenize(text: str) -> list[str]:
    return re.findall(r"[A-Za-z0-9]+(?:[-'][A-Za-z0-9]+)?|[\u4e00-\u9fff]", text.lower())


def _compact(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def _score_distribution(hits: list[RetrievalHit]) -> dict[str, object]:
    return {
        "top_score": round(hits[0].score, 4) if hits else None,
        "top_raw_score": round(hits[0].evidence_score, 4) if hits else None,
        "scores": [round(hit.score, 4) for hit in hits],
        "raw_scores": [round(hit.evidence_score, 4) for hit in hits],
    }


def _top_hits_payload(hits: list[RetrievalHit]) -> list[dict[str, object]]:
    return [
        {
            "chunk_id": hit.chunk_id,
            "title": hit.title,
            "score": round(hit.score, 4),
            "raw_score": round(hit.evidence_score, 4),
            "source": hit.source,
        }
        for hit in hits
    ]


def _evidence_strong(hits: list[RetrievalHit], min_retrieval_score: float) -> bool:
    return bool(hits) and hits[0].evidence_score >= min_retrieval_score


def _top_evidence_score(attempt: RetrievalAttempt) -> float:
    return attempt.hits[0].evidence_score if attempt.hits else 0.0


def _should_accept_attempt(
    current: RetrievalAttempt,
    candidate: RetrievalAttempt,
    *,
    min_delta: float,
) -> bool:
    return _top_evidence_score(candidate) >= _top_evidence_score(current) + min_delta


def _retrieve_attempt(
    *,
    attempt: int,
    attempt_type: str,
    query: str,
    retrieve: RetrieveFn,
    min_retrieval_score: float,
    reason: str = "",
) -> RetrievalAttempt:
    started = time.perf_counter()
    hits = retrieve(query)
    latency_ms = (time.perf_counter() - started) * 1000.0
    return RetrievalAttempt(
        attempt=attempt,
        attempt_type=attempt_type,
        query=query,
        hits=hits,
        latency_ms=latency_ms,
        evidence_strong=_evidence_strong(hits, min_retrieval_score),
        reason=reason,
    )


def check_query_sufficiency(
    query: str,
    *,
    dialog_history: tuple[str, ...] = (),
    backend: str = "rules",
) -> QuerySufficiencyResult:
    if backend != "rules":
        raise ValueError(f"Unsupported query_sufficiency_backend: {backend}")

    cleaned = _compact(query)
    tokens = _tokenize(cleaned)
    lowered = cleaned.lower()
    has_context_marker = any(marker in lowered for marker in CONTEXT_MARKERS)

    if not cleaned:
        return QuerySufficiencyResult(
            status="insufficient_no_query",
            needs_history=bool(dialog_history),
            reason="empty_query",
            backend=backend,
        )
    if len(tokens) <= 2 or (len(tokens) <= 6 and has_context_marker):
        return QuerySufficiencyResult(
            status="needs_history" if dialog_history else "insufficient_no_history",
            needs_history=bool(dialog_history),
            reason="short_or_context_dependent_query",
            backend=backend,
        )
    return QuerySufficiencyResult(
        status="standalone",
        needs_history=False,
        reason="query_has_enough_surface_context",
        backend=backend,
    )


def resolve_history_context(
    query: str,
    *,
    dialog_history: tuple[str, ...],
    backend: str = "rules",
    max_history_turns: int = 4,
) -> HistoryResolutionResult:
    if backend != "rules":
        raise ValueError(f"Unsupported history_resolution_backend: {backend}")

    cleaned_history = [_compact(item) for item in dialog_history if _compact(item)]
    if not cleaned_history:
        return HistoryResolutionResult(
            status="no_history",
            contextualized_query=query,
            used_history_count=0,
            reason="dialog_history_empty",
            backend=backend,
        )

    selected = cleaned_history[-max_history_turns:]
    history_text = " ".join(selected)
    contextualized_query = _compact(f"{history_text} {query}")
    return HistoryResolutionResult(
        status="contextualized",
        contextualized_query=contextualized_query,
        used_history_count=len(selected),
        reason="used_recent_dialog_history",
        backend=backend,
    )


def _legacy_retrieval(
    *,
    query: str,
    dialog_history: tuple[str, ...],
    domain: str,
    retrieve: RetrieveFn,
    min_retrieval_score: float,
    query_expansion_mode: str,
    query_rewrite_backend: str,
    retriever_backend: str,
    retriever_notes: list[str],
) -> RetrievalRepairResult:
    rewrite_result = rewrite_query_for_domain(
        query,
        domain,
        dialog_history,
        rewrite_backend=query_rewrite_backend,
        expansion_mode=query_expansion_mode,
    )
    retrieval_query = rewrite_result.rewritten_query
    attempt = _retrieve_attempt(
        attempt=1,
        attempt_type="legacy_rewrite_then_retrieve",
        query=retrieval_query,
        retrieve=retrieve,
        min_retrieval_score=min_retrieval_score,
        reason="retrieval_repair_disabled",
    )
    trace = (
        {"stage": "query_rewrite", **rewrite_result.to_dict()},
        {
            "stage": "prepare_retrieval",
            "original_query": query,
            "retrieval_query": retrieval_query,
            "query_expansions": list(rewrite_result.expansion_rules),
            "retrieval_repair_enabled": False,
        },
        {
            "stage": "retrieve",
            "backend": retriever_backend,
            "notes": retriever_notes,
            "retrieval_query": retrieval_query,
            "query_expansions": list(rewrite_result.expansion_rules),
            "score_distribution": _score_distribution(attempt.hits),
            "top_hits": _top_hits_payload(attempt.hits),
        },
    )
    return RetrievalRepairResult(
        original_query=query,
        retrieval_query=retrieval_query,
        hits=attempt.hits,
        query_expansions=rewrite_result.expansion_rules,
        query_rewrite_result=rewrite_result,
        attempts=(attempt,),
        rewritten_query=retrieval_query,
        status="legacy",
        trace=trace,
    )


def run_retrieval_repair(
    *,
    query: str,
    dialog_history: tuple[str, ...],
    domain: str,
    retrieve: RetrieveFn,
    min_retrieval_score: float,
    query_expansion_mode: str,
    query_rewrite_backend: str,
    config: RetrievalRepairConfig,
    retriever_backend: str = "",
    retriever_notes: list[str] | None = None,
) -> RetrievalRepairResult:
    notes = list(retriever_notes or [])
    max_attempts = max(1, int(config.max_retrieval_attempts or 1))

    if not config.enabled:
        return _legacy_retrieval(
            query=query,
            dialog_history=dialog_history,
            domain=domain,
            retrieve=retrieve,
            min_retrieval_score=min_retrieval_score,
            query_expansion_mode=query_expansion_mode,
            query_rewrite_backend=query_rewrite_backend,
            retriever_backend=retriever_backend,
            retriever_notes=notes,
        )

    trace: list[dict[str, object]] = [
        {
            "stage": "retrieval_repair_start",
            "enabled": True,
            "original_query": query,
            "domain": domain,
            "max_retrieval_attempts": max_attempts,
            "query_sufficiency_backend": config.query_sufficiency_backend,
            "history_resolution_backend": config.history_resolution_backend,
            "rewrite_backend": config.rewrite_backend,
        }
    ]
    attempts: list[RetrievalAttempt] = []

    raw_attempt = _retrieve_attempt(
        attempt=1,
        attempt_type="raw_query",
        query=query,
        retrieve=retrieve,
        min_retrieval_score=min_retrieval_score,
        reason="raw_request_query_first",
    )
    attempts.append(raw_attempt)
    if config.write_attempt_trace:
        trace.append(raw_attempt.to_trace())

    query_sufficiency = check_query_sufficiency(
        query,
        dialog_history=dialog_history,
        backend=config.query_sufficiency_backend,
    )
    trace.append({"stage": "query_sufficiency_check", **query_sufficiency.to_dict()})

    final_attempt = raw_attempt
    history_resolution: HistoryResolutionResult | None = None
    contextualized_query = ""

    if not raw_attempt.evidence_strong and query_sufficiency.needs_history and len(attempts) < max_attempts:
        history_resolution = resolve_history_context(
            query,
            dialog_history=dialog_history,
            backend=config.history_resolution_backend,
        )
        contextualized_query = history_resolution.contextualized_query
        trace.append({"stage": "history_resolution_check", **history_resolution.to_dict()})
        if contextualized_query and contextualized_query != query:
            context_attempt = _retrieve_attempt(
                attempt=len(attempts) + 1,
                attempt_type="history_contextualized_query",
                query=contextualized_query,
                retrieve=retrieve,
                min_retrieval_score=min_retrieval_score,
                reason=history_resolution.reason,
            )
            attempts.append(context_attempt)
            if config.write_attempt_trace:
                trace.append(context_attempt.to_trace())
            if _should_accept_attempt(
                final_attempt,
                context_attempt,
                min_delta=config.accept_repair_score_delta,
            ):
                final_attempt = context_attempt
                trace.append(
                    {
                        "stage": "retrieval_attempt_selection",
                        "selected_attempt": context_attempt.attempt,
                        "selected_attempt_type": context_attempt.attempt_type,
                        "previous_attempt": attempts[-2].attempt,
                        "reason": "candidate_score_delta_met",
                        "accept_repair_score_delta": config.accept_repair_score_delta,
                    }
                )
            else:
                trace.append(
                    {
                        "stage": "retrieval_attempt_selection",
                        "selected_attempt": final_attempt.attempt,
                        "selected_attempt_type": final_attempt.attempt_type,
                        "rejected_attempt": context_attempt.attempt,
                        "rejected_attempt_type": context_attempt.attempt_type,
                        "reason": "candidate_score_delta_not_met",
                        "accept_repair_score_delta": config.accept_repair_score_delta,
                    }
                )
    elif not query_sufficiency.needs_history:
        trace.append(
            {
                "stage": "history_resolution_check",
                "status": "skipped",
                "reason": "query_sufficiency_standalone",
                "used_history_count": 0,
                "contextualized_query": "",
                "backend": config.history_resolution_backend,
            }
        )
    else:
        trace.append(
            {
                "stage": "history_resolution_check",
                "status": "skipped",
                "reason": "max_attempts_reached_or_raw_supported",
                "used_history_count": 0,
                "contextualized_query": "",
                "backend": config.history_resolution_backend,
            }
        )

    rewrite_result: QueryRewriteResult | None = None
    rewrite_base_query = contextualized_query or query
    if not final_attempt.evidence_strong and len(attempts) < max_attempts:
        rewrite_result = rewrite_query_for_domain(
            rewrite_base_query,
            domain,
            (),
            rewrite_backend=config.rewrite_backend or query_rewrite_backend,
            expansion_mode=query_expansion_mode,
        )
        trace.append({"stage": "repair_query_rewrite", **rewrite_result.to_dict()})
        if rewrite_result.rewritten_query != rewrite_base_query:
            rewrite_attempt = _retrieve_attempt(
                attempt=len(attempts) + 1,
                attempt_type="repair_rewritten_query",
                query=rewrite_result.rewritten_query,
                retrieve=retrieve,
                min_retrieval_score=min_retrieval_score,
                reason=rewrite_result.rewrite_reason,
            )
            attempts.append(rewrite_attempt)
            if config.write_attempt_trace:
                trace.append(rewrite_attempt.to_trace())
            if _should_accept_attempt(
                final_attempt,
                rewrite_attempt,
                min_delta=config.accept_repair_score_delta,
            ):
                final_attempt = rewrite_attempt
                trace.append(
                    {
                        "stage": "retrieval_attempt_selection",
                        "selected_attempt": rewrite_attempt.attempt,
                        "selected_attempt_type": rewrite_attempt.attempt_type,
                        "previous_attempt": attempts[-2].attempt,
                        "reason": "candidate_score_delta_met",
                        "accept_repair_score_delta": config.accept_repair_score_delta,
                    }
                )
            else:
                trace.append(
                    {
                        "stage": "retrieval_attempt_selection",
                        "selected_attempt": final_attempt.attempt,
                        "selected_attempt_type": final_attempt.attempt_type,
                        "rejected_attempt": rewrite_attempt.attempt,
                        "rejected_attempt_type": rewrite_attempt.attempt_type,
                        "reason": "candidate_score_delta_not_met",
                        "accept_repair_score_delta": config.accept_repair_score_delta,
                    }
                )
    elif not final_attempt.evidence_strong:
        trace.append(
            {
                "stage": "repair_query_rewrite",
                "rewrite_changed": False,
                "rewrite_reason": "max_attempts_reached",
                "rewrite_backend": config.rewrite_backend or query_rewrite_backend,
            }
        )

    status = "evidence_ready" if final_attempt.evidence_strong else "evidence_weak"
    trace.extend(
        [
            {
                "stage": "retrieval_repair_summary",
                "status": status,
                "attempt_count": len(attempts),
                "selected_attempt": final_attempt.attempt,
                "selected_attempt_type": final_attempt.attempt_type,
                "retrieval_query": final_attempt.query,
                "query_expansions": list(rewrite_result.expansion_rules) if rewrite_result else [],
                "top_raw_score": round(final_attempt.hits[0].evidence_score, 4) if final_attempt.hits else None,
                "min_retrieval_score": min_retrieval_score,
            },
            {
                "stage": "retrieve",
                "backend": retriever_backend,
                "notes": notes,
                "retrieval_query": final_attempt.query,
                "query_expansions": list(rewrite_result.expansion_rules) if rewrite_result else [],
                "score_distribution": _score_distribution(final_attempt.hits),
                "top_hits": _top_hits_payload(final_attempt.hits),
            },
        ]
    )
    return RetrievalRepairResult(
        original_query=query,
        retrieval_query=final_attempt.query,
        hits=final_attempt.hits,
        query_expansions=rewrite_result.expansion_rules if rewrite_result else (),
        query_rewrite_result=rewrite_result,
        attempts=tuple(attempts),
        query_sufficiency=query_sufficiency,
        history_resolution=history_resolution,
        contextualized_query=contextualized_query,
        rewritten_query=rewrite_result.rewritten_query if rewrite_result else "",
        status=status,
        trace=tuple(trace),
    )
