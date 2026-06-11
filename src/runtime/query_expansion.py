from __future__ import annotations

from dataclasses import dataclass


QUERY_EXPANSION_MODES = ("adaptive", "full", "none", "routing-only", "retrieval-only")
QUERY_REWRITE_BACKENDS = ("none", "rules")
SHORT_QUERY_CHAR_LIMIT = 24


@dataclass(frozen=True)
class QueryExpansionRule:
    domain: str
    label: str
    marker_groups: tuple[tuple[str, ...], ...]
    expansion: str


@dataclass(frozen=True)
class QueryRewriteResult:
    original_query: str
    rewritten_query: str
    added_terms: tuple[str, ...]
    removed_terms: tuple[str, ...]
    expansion_rules: tuple[str, ...]
    rewrite_mode: str
    rewrite_backend: str
    rewrite_reason: str
    rewrite_changed: bool
    preserved_intent: bool
    error: str = ""

    def to_dict(self) -> dict[str, object]:
        return {
            "original_query": self.original_query,
            "rewritten_query": self.rewritten_query,
            "added_terms": list(self.added_terms),
            "removed_terms": list(self.removed_terms),
            "expansion_rules": list(self.expansion_rules),
            "rewrite_mode": self.rewrite_mode,
            "rewrite_backend": self.rewrite_backend,
            "rewrite_reason": self.rewrite_reason,
            "rewrite_changed": self.rewrite_changed,
            "preserved_intent": self.preserved_intent,
            "error": self.error,
        }


QUERY_EXPANSION_RULES: tuple[QueryExpansionRule, ...] = (
    QueryExpansionRule(
        domain="medicare",
        label="medicare_late_enrollment_penalty",
        marker_groups=(
            ("晚注册", "延迟注册", "晚登记", "迟注册", "late enrollment"),
            ("罚金", "罚钱", "penalty", "保费"),
        ),
        expansion=(
            "Medicare Part B late enrollment penalty monthly premium "
            "Initial Enrollment Period Special Enrollment Period 晚注册 投保 罚金"
        ),
    ),
    QueryExpansionRule(
        domain="medicare",
        label="medicare_employer_coverage_sep",
        marker_groups=(
            ("公司保险", "雇主保险", "employer coverage", "工作保险"),
            ("特殊注册", "特殊投保", "特殊登记", "离开", "结束", "失去"),
        ),
        expansion=(
            "Medicare Special Enrollment Period employer coverage ended "
            "group health plan special enrollment 公司保险结束 特殊注册"
        ),
    ),
    QueryExpansionRule(
        domain="medicare",
        label="medicare_part_d_drug_penalty",
        marker_groups=(
            ("处方药", "药保", "药物保险", "part d"),
            ("中断", "断保", "罚金", "罚钱", "penalty"),
        ),
        expansion=(
            "Medicare Part D prescription drug coverage late enrollment penalty "
            "creditable drug coverage 处方药保险 中断 罚金"
        ),
    ),
    QueryExpansionRule(
        domain="irs",
        label="irs_payment_plan",
        marker_groups=(
            ("欠税", "税款", "tax due", "balance due"),
            ("分期", "按月", "月付", "还", "payment plan", "installment"),
        ),
        expansion=(
            "IRS payment plan installment agreement online payment agreement "
            "short-term long-term 按月付款 分期付款 欠税"
        ),
    ),
    QueryExpansionRule(
        domain="irs",
        label="irs_extension_file_pay",
        marker_groups=(
            ("报税", "申报", "filing", "file"),
            ("延期", "extension"),
        ),
        expansion=(
            "IRS extension to file not extension to pay filing deadline payment time "
            "Form 4868 延期申报 不等于 延期交税"
        ),
    ),
    QueryExpansionRule(
        domain="irs",
        label="irs_tax_refund",
        marker_groups=(("退税", "tax refund"),),
        expansion="IRS tax refund refund status tax return 退税",
    ),
    QueryExpansionRule(
        domain="ssa",
        label="ssa_retirement_age",
        marker_groups=(
            ("退休金", "退休福利", "retirement benefits", "社保退休"),
            ("最早", "几岁", "年龄", "领取", "领", "开始"),
        ),
        expansion=(
            "Social Security retirement benefits age 62 monthly retirement benefits "
            "SSA 社保退休金 最早 62 岁 领取"
        ),
    ),
    QueryExpansionRule(
        domain="ssa",
        label="ssa_ssi_low_income",
        marker_groups=(
            ("低收入", "老人", "65", "资源有限", "income", "resources"),
            ("ssi", "补助", "月度支付"),
        ),
        expansion=(
            "Supplemental Security Income SSI low income resources age 65 disability "
            "SSA 低收入 老人 月度支付"
        ),
    ),
    QueryExpansionRule(
        domain="studentaid",
        label="studentaid_tpd_discharge",
        marker_groups=(
            ("永久残疾", "永久残障", "残障", "残疾", "disability"),
            ("学生贷款", "联邦学生贷款", "助学贷款", "贷款", "tpd", "免", "减免", "discharge"),
        ),
        expansion=(
            "Federal Student Aid TPD discharge total and permanent disability "
            "federal student loan discharge TEACH Grant 永久残障 学生贷款 减免"
        ),
    ),
    QueryExpansionRule(
        domain="studentaid",
        label="studentaid_fafsa_citizenship",
        marker_groups=(
            ("fafsa",),
            ("公民身份", "citizenship", "eligible noncitizen", "资助资格"),
        ),
        expansion=(
            "FAFSA citizenship status eligible noncitizen Federal Student Aid eligibility "
            "公民身份 资助资格"
        ),
    ),
    QueryExpansionRule(
        domain="studentaid",
        label="studentaid_tpd_status",
        marker_groups=(
            ("tpd",),
            ("申请状态", "进度", "状态", "追踪", "查"),
        ),
        expansion="StudentAid.gov TPD application status track application 申请状态 追踪",
    ),
)


def _matches_rule(text: str, rule: QueryExpansionRule) -> bool:
    lowered = text.lower()
    return all(
        any(marker.lower() in lowered for marker in marker_group)
        for marker_group in rule.marker_groups
    )


def matched_query_expansions(
    text: str,
    *,
    domain: str | None = None,
) -> tuple[QueryExpansionRule, ...]:
    return tuple(
        rule
        for rule in QUERY_EXPANSION_RULES
        if (domain is None or rule.domain == domain) and _matches_rule(text, rule)
    )


def expand_query_for_routing(text: str) -> tuple[str, tuple[QueryExpansionRule, ...]]:
    rules = matched_query_expansions(text)
    if not rules:
        return text, ()
    expansion_lines = [
        f"domain_hint:{rule.domain}:{rule.label} {rule.expansion}" for rule in rules
    ]
    return "\n".join([text, *expansion_lines]), rules


def uses_routing_expansion(mode: str) -> bool:
    normalized = mode.strip().lower()
    if normalized not in QUERY_EXPANSION_MODES:
        raise ValueError(f"Unsupported query expansion mode: {mode}")
    return normalized in {"adaptive", "full", "routing-only"}


def uses_retrieval_expansion(mode: str) -> bool:
    normalized = mode.strip().lower()
    if normalized not in QUERY_EXPANSION_MODES:
        raise ValueError(f"Unsupported query expansion mode: {mode}")
    return normalized in {"full", "retrieval-only"}


def uses_retrieval_expansion_for_query(
    mode: str,
    query: str,
    dialog_history: tuple[str, ...] = (),
) -> bool:
    normalized = mode.strip().lower()
    if normalized != "adaptive":
        return uses_retrieval_expansion(normalized)
    if dialog_history:
        return False
    compact_query = "".join(query.split())
    return len(compact_query) <= SHORT_QUERY_CHAR_LIMIT


def expand_query_for_domain(
    query: str,
    domain: str,
    dialog_history: tuple[str, ...] = (),
) -> tuple[str, tuple[QueryExpansionRule, ...]]:
    context_text = "\n".join([query, *dialog_history]).strip()
    rules = matched_query_expansions(context_text, domain=domain)
    if not rules:
        return query, ()
    return " ".join([query, *(rule.expansion for rule in rules)]), rules


def rewrite_query_for_domain(
    query: str,
    domain: str,
    dialog_history: tuple[str, ...] = (),
    *,
    rewrite_backend: str = "rules",
    expansion_mode: str = "adaptive",
) -> QueryRewriteResult:
    normalized_backend = rewrite_backend.strip().lower()
    if normalized_backend not in QUERY_REWRITE_BACKENDS:
        raise ValueError(f"Unsupported query rewrite backend: {rewrite_backend}")
    normalized_mode = expansion_mode.strip().lower()
    if normalized_mode not in QUERY_EXPANSION_MODES:
        raise ValueError(f"Unsupported query expansion mode: {expansion_mode}")

    if normalized_backend == "none":
        return QueryRewriteResult(
            original_query=query,
            rewritten_query=query,
            added_terms=(),
            removed_terms=(),
            expansion_rules=(),
            rewrite_mode=normalized_mode,
            rewrite_backend=normalized_backend,
            rewrite_reason="backend_disabled",
            rewrite_changed=False,
            preserved_intent=True,
        )

    if not uses_retrieval_expansion_for_query(normalized_mode, query, dialog_history):
        return QueryRewriteResult(
            original_query=query,
            rewritten_query=query,
            added_terms=(),
            removed_terms=(),
            expansion_rules=(),
            rewrite_mode=normalized_mode,
            rewrite_backend=normalized_backend,
            rewrite_reason="rules_not_applicable_for_mode_or_context",
            rewrite_changed=False,
            preserved_intent=True,
        )

    rewritten_query, rules = expand_query_for_domain(query, domain, dialog_history)
    labels = tuple(rule.label for rule in rules)
    added_terms = tuple(rule.expansion for rule in rules)
    return QueryRewriteResult(
        original_query=query,
        rewritten_query=rewritten_query,
        added_terms=added_terms,
        removed_terms=(),
        expansion_rules=labels,
        rewrite_mode=normalized_mode,
        rewrite_backend=normalized_backend,
        rewrite_reason="matched_domain_rules" if rules else "no_matching_rules",
        rewrite_changed=rewritten_query != query,
        preserved_intent=True,
    )
