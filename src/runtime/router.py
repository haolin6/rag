from __future__ import annotations

import math
from collections.abc import Callable

from sklearn.metrics.pairwise import cosine_similarity

from src.rag.embeddings import Embedder
from src.rag.retriever import Bm25Index
from src.runtime.query_expansion import expand_query_for_routing, uses_routing_expansion
from src.runtime.types import DomainSpec, RouterDecision

ROUTER_BACKENDS = (
    "tfidf_profile",
    "bm25_profile",
    "keyword_tfidf",
    "keyword_bm25",
    "dense_profile",
    "hybrid_profile",
)


def _match_keywords(query_text: str, keywords: tuple[str, ...]) -> list[str]:
    lowered = query_text.lower()
    return [keyword for keyword in keywords if keyword.lower() in lowered]


def _is_ssi_student_loan_ambiguous(query_text: str) -> bool:
    lowered = query_text.lower()
    has_ssi = "ssi" in lowered or "supplemental security income" in lowered
    has_student_loan = any(
        marker in lowered
        for marker in (
            "student loan",
            "federal student loan",
            "学生贷款",
            "联邦学生贷款",
            "tpd",
        )
    )
    asks_relationship = any(
        marker in lowered
        for marker in (
            "先申请",
            "还是先",
            "自动",
            "免掉",
            "免除",
            "forgive",
            "discharge",
        )
    )
    return has_ssi and has_student_loan and asks_relationship


def _detect_cross_domain_ambiguity(query_text: str) -> tuple[str, str, str] | None:
    lowered = query_text.lower()
    if _looks_like_consumer_refund(lowered):
        return ("irs", "studentaid", "consumer refund/support issue is outside supported public-service domains")
    if _looks_like_unsupported_medigap_travel(lowered):
        return ("medicare", "", "Medigap overseas emergency coverage is not covered by the teaching knowledge base")
    if _looks_like_studentaid_tpd_qualification_path(lowered):
        return None

    relationship_markers = (
        "影响",
        "自动",
        "替代",
        "顶替",
        "能不能代替",
        "能不能顶",
        "会不会",
        "会让",
        "是否",
        "是不是",
        "先申请",
        "还是先",
        "先办",
        "先弄",
        "先搞",
        "先看",
        "哪个先",
        "一个系统",
        "affect",
        "replace",
        "instead",
    )

    has_relationship_question = any(marker in lowered for marker in relationship_markers)
    if _is_ssi_student_loan_ambiguous(query_text):
        return ("ssa", "studentaid", "SSI/SSA benefit language mixed with student loan or TPD language")

    domain_markers = {
        "ssa": ("ssa", "social security", "社保", "退休金", "ssi", "ssdi"),
        "medicare": ("medicare", "part b", "part d", "medigap", "premium"),
        "irs": ("irs", "tax", "税", "报税", "欠税", "payment plan", "extension", "itin"),
        "studentaid": ("studentaid", "fafsa", "student loan", "学生贷款", "联邦学生贷款", "tpd"),
    }
    hits = {
        domain_id
        for domain_id, markers in domain_markers.items()
        if any(marker in lowered for marker in markers)
    }
    if len(hits) < 2 or not has_relationship_question:
        return None

    priority_pairs = (
        ("ssa", "medicare"),
        ("irs", "medicare"),
        ("studentaid", "irs"),
        ("ssa", "studentaid"),
    )
    for first, second in priority_pairs:
        if first in hits and second in hits:
            return (first, second, f"cross-domain relationship question: {first} mixed with {second}")
    first, second = sorted(hits)[:2]
    return (first, second, f"cross-domain relationship question: {first} mixed with {second}")


def _looks_like_consumer_refund(lowered_query: str) -> bool:
    refund_markers = ("退款", "refund")
    commerce_markers = ("支付宝", "商家", "商品", "订单", "发货", "快递", "merchant", "seller", "shipping")
    tax_refund_markers = ("退税", "tax refund", "irs refund")
    return (
        any(marker in lowered_query for marker in refund_markers)
        and any(marker in lowered_query for marker in commerce_markers)
        and not any(marker in lowered_query for marker in tax_refund_markers)
    )


def _looks_like_unsupported_medigap_travel(lowered_query: str) -> bool:
    medigap_markers = ("medigap",)
    unsupported_markers = ("海外", "旅行", "急诊", "国外", "travel", "foreign", "emergency")
    return any(marker in lowered_query for marker in medigap_markers) and any(
        marker in lowered_query for marker in unsupported_markers
    )


def _looks_like_studentaid_tpd_qualification_path(lowered_query: str) -> bool:
    has_student_loan_tpd = (
        "tpd" in lowered_query
        and any(marker in lowered_query for marker in ("学生贷款", "联邦学生贷款", "student loan", "federal student loan"))
    )
    qualification_markers = (
        "路径",
        "证明",
        "资格",
        "算不算",
        "va",
        "医生",
        "medical professional",
        "ssa disability",
    )
    relationship_system_markers = ("一个系统", "同一个系统", "自动", "直接")
    return (
        has_student_loan_tpd
        and any(marker in lowered_query for marker in qualification_markers)
        and not any(marker in lowered_query for marker in relationship_system_markers)
    )


class DomainRouter:
    def __init__(
        self,
        specs: dict[str, DomainSpec],
        embedder_builder: Callable[[], Embedder],
        query_expansion_mode: str = "adaptive",
        router_backend: str = "keyword_tfidf",
    ) -> None:
        self.specs = specs
        self.router_backend = router_backend.strip().lower()
        if self.router_backend not in ROUTER_BACKENDS:
            raise ValueError(f"Unsupported router backend: {router_backend}")
        self.embedder = embedder_builder()
        self.query_expansion_mode = query_expansion_mode
        self._domain_ids = sorted(specs)
        self._profile_texts = [self._build_profile_text(specs[item]) for item in self._domain_ids]
        self.embedder.fit(self._profile_texts)
        self._profile_embeddings = self.embedder.encode(self._profile_texts)
        self._bm25_index = Bm25Index(self._profile_texts)

    def _build_profile_text(self, spec: DomainSpec) -> str:
        segments = [
            spec.display_name,
            spec.description,
            " ".join(spec.routing_keywords),
            " ".join(spec.routing_examples),
            " ".join(spec.domain_boundary_hints),
        ]
        return "\n".join(part for part in segments if part.strip())

    def route(self, query: str, dialog_history: tuple[str, ...] = ()) -> RouterDecision:
        full_query = "\n".join([query, *dialog_history]).strip()
        ambiguity = _detect_cross_domain_ambiguity(full_query)
        if ambiguity is not None:
            first_domain, second_domain, reason = ambiguity
            top2_domains = (first_domain, second_domain) if second_domain else (first_domain,)
            raw_scores = {first_domain: 0.35}
            if second_domain:
                raw_scores[second_domain] = 0.35
            return RouterDecision(
                domain="",
                confidence=0.35,
                reason=reason,
                top2_domains=top2_domains,
                raw_scores=raw_scores,
            )

        if uses_routing_expansion(self.query_expansion_mode):
            scoring_query, expansion_rules = expand_query_for_routing(full_query)
        else:
            scoring_query, expansion_rules = full_query, ()
        base_scores = self._base_scores(scoring_query)

        scored_items: list[tuple[str, float, list[str]]] = []
        for domain_id, base_score in zip(self._domain_ids, base_scores, strict=True):
            spec = self.specs[domain_id]
            matched_keywords = _match_keywords(scoring_query, spec.routing_keywords)
            keyword_boost = min(0.3, 0.08 * len(set(matched_keywords))) if self._uses_keyword_boost() else 0.0
            adjusted_score = max(0.0, float(base_score)) + keyword_boost
            scored_items.append((domain_id, adjusted_score, matched_keywords))

        ranked = sorted(scored_items, key=lambda item: item[1], reverse=True)
        top1_domain, top1_score, top1_keywords = ranked[0]
        top2_domain, top2_score, _ = ranked[1]
        all_scores = [item[1] for item in ranked]

        if top1_score <= 0.0:
            return RouterDecision(
                domain="",
                confidence=0.0,
                reason="no domain profile matched the query",
                top2_domains=(),
                raw_scores={domain_id: score for domain_id, score, _ in ranked},
            )

        scaled = [math.exp(score * 6.0) for score in all_scores]
        softmax_top1 = scaled[0] / sum(scaled)
        margin = max(0.0, top1_score - top2_score)
        confidence = min(0.99, max(0.05, 0.45 * softmax_top1 + 0.55 * min(1.0, top1_score + margin)))

        reason_parts: list[str] = [
            f"router_backend={self.router_backend}",
            f"top score {top1_score:.3f} vs {top2_domain} {top2_score:.3f}",
        ]
        if top1_keywords:
            reason_parts.append("matched keywords: " + ", ".join(top1_keywords))
        elif self.router_backend in {"tfidf_profile", "dense_profile", "hybrid_profile"}:
            reason_parts.append("semantic match from domain profile")
        else:
            reason_parts.append("lexical match from domain profile")
        matched_expansions = [rule.label for rule in expansion_rules if rule.domain == top1_domain]
        if matched_expansions:
            reason_parts.append("expanded signals: " + ", ".join(matched_expansions))

        top2_domains = tuple(domain_id for domain_id, _, _ in ranked[:2])
        return RouterDecision(
            domain=top1_domain,
            confidence=confidence,
            reason="; ".join(reason_parts),
            top2_domains=top2_domains,
            raw_scores={domain_id: score for domain_id, score, _ in ranked},
        )

    def _uses_keyword_boost(self) -> bool:
        return self.router_backend in {"keyword_tfidf", "keyword_bm25"}

    def _vector_scores(self, scoring_query: str) -> list[float]:
        query_embedding = self.embedder.encode([scoring_query])
        return [float(score) for score in cosine_similarity(query_embedding, self._profile_embeddings)[0]]

    def _bm25_scores(self, scoring_query: str) -> list[float]:
        raw_scores = [float(score) for score in self._bm25_index.score(scoring_query)]
        max_score = max(raw_scores, default=0.0)
        if max_score <= 0.0:
            return [0.0 for _ in raw_scores]
        return [score / max_score for score in raw_scores]

    def _base_scores(self, scoring_query: str) -> list[float]:
        if self.router_backend in {"tfidf_profile", "keyword_tfidf", "dense_profile"}:
            return self._vector_scores(scoring_query)
        if self.router_backend in {"bm25_profile", "keyword_bm25"}:
            return self._bm25_scores(scoring_query)
        if self.router_backend == "hybrid_profile":
            vector_scores = self._vector_scores(scoring_query)
            bm25_scores = self._bm25_scores(scoring_query)
            return [
                0.5 * max(0.0, vector_score) + 0.5 * bm25_score
                for vector_score, bm25_score in zip(vector_scores, bm25_scores, strict=True)
            ]
        raise ValueError(f"Unsupported router backend: {self.router_backend}")
