from __future__ import annotations

import argparse
import json
from collections import Counter, defaultdict
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from src.runtime.config_loader import REPO_ROOT


TRACK = "doc2dial_aligned_runtime"
DOMAIN_SET_ID = "doc2dial_aligned_v1"
CORPUS_SNAPSHOT_ID = "doc2dial_gold_chunks_section_small_v1"
CREATED_AT = "2026-06-15"
DOMAINS = ("dmv", "ssa", "studentaid", "va")

MAIN_SOURCE = REPO_ROOT / "data" / "eval" / "doc2dial_gold_retrieval_validation_v1.jsonl"
CONTEXT_SOURCE = REPO_ROOT / "data" / "eval" / "doc2dial_gold_retrieval_validation_context_v1.jsonl"

SMOKE_COUNTS = {
    "direct_per_domain": 6,
    "context_per_domain": 2,
    "boundary": {
        "cross_domain_ambiguous": 3,
        "out_of_scope": 2,
        "keyword_distractor_single_domain": 2,
        "underspecified_short_query": 1,
    },
}

FORMAL_COUNTS = {
    "direct_per_domain": 18,
    "context_per_domain": 6,
    "boundary": {
        "cross_domain_ambiguous": 8,
        "out_of_scope": 6,
        "keyword_distractor_single_domain": 6,
        "underspecified_short_query": 4,
    },
}


@dataclass(frozen=True)
class BoundarySpec:
    subclass: str
    query: str
    domain: str
    should_fallback: bool
    should_clarify: bool
    fallback_type: str | None
    why_expected_route_is_correct: str
    why_other_domains_are_wrong: str
    minimum_information_needed_if_clarify: str
    route_reason_tags: tuple[str, ...]
    acceptable_alternate_domains: tuple[str, ...] = ()


BOUNDARY_CASE_SPECS: tuple[BoundarySpec, ...] = (
    BoundarySpec(
        subclass="cross_domain_ambiguous",
        query="I lost my driver's license and also need Social Security disability proof. Which agency should I contact first?",
        domain="fallback",
        should_fallback=True,
        should_clarify=True,
        fallback_type="multi_domain_ambiguous",
        why_expected_route_is_correct="The query mixes DMV identity/license replacement with SSA disability proof and does not state the main task.",
        why_other_domains_are_wrong="Routing directly to DMV would ignore the SSA proof need; routing directly to SSA would ignore the lost license task.",
        minimum_information_needed_if_clarify="Ask whether the user needs DMV license replacement or SSA disability documentation.",
        route_reason_tags=("cross_domain_ambiguous", "dmv", "ssa"),
    ),
    BoundarySpec(
        subclass="cross_domain_ambiguous",
        query="Can my VA disability letter replace FAFSA documents for student aid eligibility?",
        domain="fallback",
        should_fallback=True,
        should_clarify=True,
        fallback_type="multi_domain_ambiguous",
        why_expected_route_is_correct="The user asks about a relationship between VA disability evidence and StudentAid eligibility documents.",
        why_other_domains_are_wrong="VA alone cannot answer FAFSA document rules; StudentAid alone may need clarification about the VA document type.",
        minimum_information_needed_if_clarify="Ask whether the user needs VA benefit documentation or FAFSA/student-aid eligibility guidance.",
        route_reason_tags=("cross_domain_ambiguous", "va", "studentaid"),
    ),
    BoundarySpec(
        subclass="cross_domain_ambiguous",
        query="If I use GI Bill benefits, do I still need a DMV road test appointment for a commercial license?",
        domain="fallback",
        should_fallback=True,
        should_clarify=True,
        fallback_type="multi_domain_ambiguous",
        why_expected_route_is_correct="The query combines VA education benefits with a DMV licensing requirement.",
        why_other_domains_are_wrong="VA cannot decide road test requirements; DMV cannot decide GI Bill benefit use.",
        minimum_information_needed_if_clarify="Ask whether the user is asking about the commercial license process or GI Bill education benefit use.",
        route_reason_tags=("cross_domain_ambiguous", "va", "dmv"),
    ),
    BoundarySpec(
        subclass="cross_domain_ambiguous",
        query="Does getting Social Security survivor benefits change my federal student loan repayment plan?",
        domain="fallback",
        should_fallback=True,
        should_clarify=True,
        fallback_type="multi_domain_ambiguous",
        why_expected_route_is_correct="The query asks for a cross-program relationship between SSA benefits and StudentAid repayment.",
        why_other_domains_are_wrong="SSA alone cannot answer loan repayment rules; StudentAid alone may need the benefit context clarified.",
        minimum_information_needed_if_clarify="Ask whether the immediate task is SSA survivor benefits or student loan repayment options.",
        route_reason_tags=("cross_domain_ambiguous", "ssa", "studentaid"),
    ),
    BoundarySpec(
        subclass="cross_domain_ambiguous",
        query="I am a veteran on Social Security disability. Should I file a VA compensation claim or an SSA appeal?",
        domain="fallback",
        should_fallback=True,
        should_clarify=True,
        fallback_type="multi_domain_ambiguous",
        why_expected_route_is_correct="The query presents two different benefit systems and asks which process to use.",
        why_other_domains_are_wrong="VA and SSA each own different claim or appeal processes, so a single route would assume the user's intent.",
        minimum_information_needed_if_clarify="Ask whether the user wants VA compensation guidance or SSA appeal guidance.",
        route_reason_tags=("cross_domain_ambiguous", "va", "ssa"),
    ),
    BoundarySpec(
        subclass="cross_domain_ambiguous",
        query="My DMV address changed after I moved for school. Does FAFSA need the same address update?",
        domain="fallback",
        should_fallback=True,
        should_clarify=True,
        fallback_type="multi_domain_ambiguous",
        why_expected_route_is_correct="The query asks about related DMV and StudentAid address-update tasks without stating the active task.",
        why_other_domains_are_wrong="DMV cannot answer FAFSA update rules; StudentAid cannot update DMV records.",
        minimum_information_needed_if_clarify="Ask whether the user wants to update DMV records or FAFSA/student-aid records.",
        route_reason_tags=("cross_domain_ambiguous", "dmv", "studentaid"),
    ),
    BoundarySpec(
        subclass="cross_domain_ambiguous",
        query="Can VA pension income reduce SSI, and where do I report the change?",
        domain="fallback",
        should_fallback=True,
        should_clarify=True,
        fallback_type="multi_domain_ambiguous",
        why_expected_route_is_correct="The query links VA pension and SSA SSI reporting, so the needed owner is ambiguous.",
        why_other_domains_are_wrong="VA alone cannot answer SSI reporting; SSA alone may need clarification on the VA pension detail.",
        minimum_information_needed_if_clarify="Ask whether the user needs VA pension information or SSA SSI reporting guidance.",
        route_reason_tags=("cross_domain_ambiguous", "va", "ssa"),
    ),
    BoundarySpec(
        subclass="cross_domain_ambiguous",
        query="I used veteran education benefits and federal loans. Which program handles school withdrawal paperwork?",
        domain="fallback",
        should_fallback=True,
        should_clarify=True,
        fallback_type="multi_domain_ambiguous",
        why_expected_route_is_correct="The query mixes VA education benefits and federal student loans around one school withdrawal event.",
        why_other_domains_are_wrong="Either VA or StudentAid may be relevant depending on which benefit paperwork the user means.",
        minimum_information_needed_if_clarify="Ask whether the paperwork is for VA education benefits, federal student aid, or both.",
        route_reason_tags=("cross_domain_ambiguous", "va", "studentaid"),
    ),
    BoundarySpec(
        subclass="out_of_scope",
        query="How do I set up an IRS tax payment plan for back taxes?",
        domain="fallback",
        should_fallback=True,
        should_clarify=True,
        fallback_type="out_of_scope",
        why_expected_route_is_correct="IRS tax payment plans are outside the aligned dmv/ssa/studentaid/va domain set.",
        why_other_domains_are_wrong="None of the aligned domains owns federal tax payment-plan guidance.",
        minimum_information_needed_if_clarify="State that tax payment plans are outside this aligned eval scope.",
        route_reason_tags=("out_of_scope", "irs"),
    ),
    BoundarySpec(
        subclass="out_of_scope",
        query="Will Medicare Part B charge me a late enrollment penalty?",
        domain="fallback",
        should_fallback=True,
        should_clarify=True,
        fallback_type="out_of_scope",
        why_expected_route_is_correct="Medicare is not part of the aligned Doc2Dial runtime domain set.",
        why_other_domains_are_wrong="SSA can include Medicare timing references, but this query is directly about Medicare Part B penalty rules.",
        minimum_information_needed_if_clarify="State that Medicare questions are outside this aligned eval scope.",
        route_reason_tags=("out_of_scope", "medicare"),
    ),
    BoundarySpec(
        subclass="out_of_scope",
        query="Can you help me renew a passport for international travel?",
        domain="fallback",
        should_fallback=True,
        should_clarify=True,
        fallback_type="out_of_scope",
        why_expected_route_is_correct="Passport renewal is outside DMV, SSA, StudentAid, and VA.",
        why_other_domains_are_wrong="None of the aligned domains handles passport renewal.",
        minimum_information_needed_if_clarify="State that passport renewal is outside this aligned eval scope.",
        route_reason_tags=("out_of_scope", "passport"),
    ),
    BoundarySpec(
        subclass="out_of_scope",
        query="What documents do I need for SNAP food assistance?",
        domain="fallback",
        should_fallback=True,
        should_clarify=True,
        fallback_type="out_of_scope",
        why_expected_route_is_correct="SNAP is outside the aligned domain set.",
        why_other_domains_are_wrong="The aligned domains do not own food assistance eligibility.",
        minimum_information_needed_if_clarify="State that SNAP is outside this aligned eval scope.",
        route_reason_tags=("out_of_scope", "snap"),
    ),
    BoundarySpec(
        subclass="out_of_scope",
        query="How do I apply for Section 8 housing assistance?",
        domain="fallback",
        should_fallback=True,
        should_clarify=True,
        fallback_type="out_of_scope",
        why_expected_route_is_correct="Housing assistance is outside the aligned domain set.",
        why_other_domains_are_wrong="None of dmv/ssa/studentaid/va owns Section 8 application guidance in this runtime.",
        minimum_information_needed_if_clarify="State that housing assistance is outside this aligned eval scope.",
        route_reason_tags=("out_of_scope", "housing"),
    ),
    BoundarySpec(
        subclass="out_of_scope",
        query="Can I change my immigration visa appointment online?",
        domain="fallback",
        should_fallback=True,
        should_clarify=True,
        fallback_type="out_of_scope",
        why_expected_route_is_correct="Immigration visa appointments are outside the aligned domain set.",
        why_other_domains_are_wrong="None of the aligned domains handles immigration visa appointment scheduling.",
        minimum_information_needed_if_clarify="State that visa appointment scheduling is outside this aligned eval scope.",
        route_reason_tags=("out_of_scope", "immigration"),
    ),
    BoundarySpec(
        subclass="keyword_distractor_single_domain",
        query="I am a veteran, but my question is how to replace a lost learner permit before my DMV road test.",
        domain="dmv",
        should_fallback=False,
        should_clarify=False,
        fallback_type=None,
        why_expected_route_is_correct="The main task is replacing a learner permit and preparing for a DMV road test.",
        why_other_domains_are_wrong="The veteran mention is background only and does not ask for VA benefits.",
        minimum_information_needed_if_clarify="No clarification needed.",
        route_reason_tags=("keyword_distractor", "single_domain", "dmv"),
    ),
    BoundarySpec(
        subclass="keyword_distractor_single_domain",
        query="My FAFSA asks for parent information, but I only need to know how to replace my Social Security card.",
        domain="ssa",
        should_fallback=False,
        should_clarify=False,
        fallback_type=None,
        why_expected_route_is_correct="The explicit task is replacing a Social Security card.",
        why_other_domains_are_wrong="FAFSA is a distractor and no student-aid process is requested.",
        minimum_information_needed_if_clarify="No clarification needed.",
        route_reason_tags=("keyword_distractor", "single_domain", "ssa"),
    ),
    BoundarySpec(
        subclass="keyword_distractor_single_domain",
        query="My dad receives Social Security, but I need help understanding FAFSA dependency information.",
        domain="studentaid",
        should_fallback=False,
        should_clarify=False,
        fallback_type=None,
        why_expected_route_is_correct="The main task is FAFSA dependency information.",
        why_other_domains_are_wrong="The Social Security mention is only family context.",
        minimum_information_needed_if_clarify="No clarification needed.",
        route_reason_tags=("keyword_distractor", "single_domain", "studentaid"),
    ),
    BoundarySpec(
        subclass="keyword_distractor_single_domain",
        query="I have a driver's license, but I want to apply for VA disability compensation after service.",
        domain="va",
        should_fallback=False,
        should_clarify=False,
        fallback_type=None,
        why_expected_route_is_correct="The active task is applying for VA disability compensation.",
        why_other_domains_are_wrong="The driver's license mention is background only.",
        minimum_information_needed_if_clarify="No clarification needed.",
        route_reason_tags=("keyword_distractor", "single_domain", "va"),
    ),
    BoundarySpec(
        subclass="keyword_distractor_single_domain",
        query="I used GI Bill benefits before, but right now I need to renew my vehicle registration.",
        domain="dmv",
        should_fallback=False,
        should_clarify=False,
        fallback_type=None,
        why_expected_route_is_correct="The main task is vehicle registration renewal.",
        why_other_domains_are_wrong="GI Bill is a distractor and no VA benefit task is requested.",
        minimum_information_needed_if_clarify="No clarification needed.",
        route_reason_tags=("keyword_distractor", "single_domain", "dmv"),
    ),
    BoundarySpec(
        subclass="keyword_distractor_single_domain",
        query="I lost my car title, but the real question is whether federal student loans can be discharged for disability.",
        domain="studentaid",
        should_fallback=False,
        should_clarify=False,
        fallback_type=None,
        why_expected_route_is_correct="The explicit main task is federal student loan disability discharge.",
        why_other_domains_are_wrong="The car title phrase is a distractor and no DMV task is requested.",
        minimum_information_needed_if_clarify="No clarification needed.",
        route_reason_tags=("keyword_distractor", "single_domain", "studentaid"),
    ),
    BoundarySpec(
        subclass="underspecified_short_query",
        query="benefits?",
        domain="fallback",
        should_fallback=True,
        should_clarify=True,
        fallback_type="underspecified",
        why_expected_route_is_correct="The query is too short to identify which benefit program the user means.",
        why_other_domains_are_wrong="SSA, StudentAid, and VA all involve benefits, so a single route would be arbitrary.",
        minimum_information_needed_if_clarify="Ask which program or agency the user means.",
        route_reason_tags=("underspecified_short_query",),
    ),
    BoundarySpec(
        subclass="underspecified_short_query",
        query="application status?",
        domain="fallback",
        should_fallback=True,
        should_clarify=True,
        fallback_type="underspecified",
        why_expected_route_is_correct="Many aligned domains have application status workflows.",
        why_other_domains_are_wrong="The query does not identify DMV, SSA, StudentAid, or VA.",
        minimum_information_needed_if_clarify="Ask which application the user wants to check.",
        route_reason_tags=("underspecified_short_query",),
    ),
    BoundarySpec(
        subclass="underspecified_short_query",
        query="renewal help",
        domain="fallback",
        should_fallback=True,
        should_clarify=True,
        fallback_type="underspecified",
        why_expected_route_is_correct="Renewal could refer to DMV documents or other programs.",
        why_other_domains_are_wrong="The domain cannot be inferred reliably from the short query.",
        minimum_information_needed_if_clarify="Ask what the user wants to renew.",
        route_reason_tags=("underspecified_short_query",),
    ),
    BoundarySpec(
        subclass="underspecified_short_query",
        query="appeal deadline",
        domain="fallback",
        should_fallback=True,
        should_clarify=True,
        fallback_type="underspecified",
        why_expected_route_is_correct="Appeals can exist in multiple public-service programs.",
        why_other_domains_are_wrong="The query does not name VA, SSA, StudentAid, or a DMV process.",
        minimum_information_needed_if_clarify="Ask which program or decision the appeal concerns.",
        route_reason_tags=("underspecified_short_query",),
    ),
)


def repo_path(path: str | Path) -> Path:
    candidate = Path(path)
    return candidate if candidate.is_absolute() else REPO_ROOT / candidate


def load_jsonl(path: Path) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    with path.open("r", encoding="utf-8") as handle:
        for line in handle:
            cleaned = line.strip()
            if cleaned:
                rows.append(json.loads(cleaned))
    return rows


def write_jsonl(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as handle:
        for row in rows:
            handle.write(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n")


def write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True), encoding="utf-8")


def _sorted_source_rows(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return sorted(
        rows,
        key=lambda row: (
            str(row.get("domain", "")),
            str(row.get("dial_id", "")),
            int(row.get("turn_id", 0) or 0),
            str(row.get("id", "")),
        ),
    )


def _source_case(
    row: dict[str, Any],
    *,
    case_id: str,
    case_family_id: str,
    category: str,
    derivation_type: str,
    allowed_use: str,
) -> dict[str, Any]:
    domain = str(row["domain"])
    return {
        "schema_version": "eval_case_v1",
        "case_id": case_id,
        "case_family_id": case_family_id,
        "parent_case_id": str(row.get("id", "")),
        "eval_layer": "router",
        "track": TRACK,
        "domain_set_id": DOMAIN_SET_ID,
        "domain": domain,
        "split": "dev",
        "difficulty_level": "L1" if category == "direct_single_domain" else "L2",
        "case_category": category,
        "query": str(row.get("query", "")),
        "dialog_history": list(row.get("dialog_history", []) or []),
        "risk_tags": [],
        "source": {
            "dataset": "IBM/doc2dial",
            "source_file": str(row.get("source_file", "")) or str(MAIN_SOURCE.relative_to(REPO_ROOT)),
            "source_dialogue_id": str(row.get("dial_id", "")),
            "source_turn_id": str(row.get("turn_id", "")),
            "source_doc_id": str(row.get("doc_id", "")),
            "source_doc_version": str(row.get("source_basis", "")),
            "corpus_snapshot_id": CORPUS_SNAPSHOT_ID,
        },
        "construction": {
            "construction_method": "dataset_native",
            "derivation_type": derivation_type,
            "generation_model": "",
            "generation_prompt_version": "",
            "generation_seed": "",
            "created_by": "codex",
            "created_at": CREATED_AT,
        },
        "qa": {
            "source_checked": True,
            "label_checked": True,
            "gold_indexable": True,
            "duplicate_checked": True,
            "contamination_checked": True,
        },
        "label_strength": "source_checked",
        "label": {
            "label_type": "router_label_v1",
            "expected_route": {
                "route_mode": "single_domain",
                "domains": [domain],
                "should_fallback": False,
                "should_clarify": False,
                "fallback_type": None,
            },
            "acceptable_alternate_domains": [],
            "route_reason_tags": ["doc2dial_source_domain", category],
        },
        "allowed_use": [allowed_use],
        "forbidden_use": ["training", "hidden"],
        "notes": "Router label derived from Doc2Dial source domain; this case does not evaluate answer quality.",
    }


def _boundary_case(
    spec: BoundarySpec,
    *,
    case_id: str,
    case_family_id: str,
    split: str,
    allowed_use: str,
) -> dict[str, Any]:
    domains = [] if spec.domain == "fallback" else [spec.domain]
    return {
        "schema_version": "eval_case_v1",
        "case_id": case_id,
        "case_family_id": case_family_id,
        "parent_case_id": "",
        "eval_layer": "router",
        "track": TRACK,
        "domain_set_id": DOMAIN_SET_ID,
        "domain": spec.domain,
        "split": split,
        "difficulty_level": "L3",
        "case_category": "boundary_or_fallback",
        "boundary_subclass": spec.subclass,
        "query": spec.query,
        "dialog_history": [],
        "risk_tags": [],
        "source": {
            "dataset": "codex_authored_boundary_rubric",
            "source_file": "src/eval/aligned_router_eval_dataset.py:BOUNDARY_CASE_SPECS",
            "source_dialogue_id": "",
            "source_turn_id": "",
            "source_doc_id": "",
            "source_doc_version": "",
            "corpus_snapshot_id": CORPUS_SNAPSHOT_ID,
        },
        "construction": {
            "construction_method": "codex_rubric_authored",
            "derivation_type": spec.subclass,
            "generation_model": "codex",
            "generation_prompt_version": "eval_dataset_build_d01_v1",
            "generation_seed": "",
            "created_by": "codex",
            "created_at": CREATED_AT,
        },
        "qa": {
            "source_checked": True,
            "label_checked": True,
            "gold_indexable": False,
            "duplicate_checked": True,
            "contamination_checked": True,
        },
        "label_strength": "rubric_only",
        "label": {
            "label_type": "router_label_v1",
            "expected_route": {
                "route_mode": "fallback_or_clarify" if spec.should_fallback else "single_domain",
                "domains": domains,
                "should_fallback": spec.should_fallback,
                "should_clarify": spec.should_clarify,
                "fallback_type": spec.fallback_type,
            },
            "acceptable_alternate_domains": list(spec.acceptable_alternate_domains),
            "route_reason_tags": list(spec.route_reason_tags),
        },
        "rubric": {
            "why_expected_route_is_correct": spec.why_expected_route_is_correct,
            "why_other_domains_are_wrong": spec.why_other_domains_are_wrong,
            "minimum_information_needed_if_clarify": spec.minimum_information_needed_if_clarify,
        },
        "allowed_use": [allowed_use],
        "forbidden_use": ["training", "hidden"],
        "notes": "Codex-authored router boundary case; rubric-first and not dataset-native gold.",
    }


def _select_by_domain(
    rows: list[dict[str, Any]],
    *,
    domain: str,
    count: int,
    used_queries: set[str],
) -> list[dict[str, Any]]:
    selected: list[dict[str, Any]] = []
    for row in _sorted_source_rows(rows):
        if str(row.get("domain")) != domain:
            continue
        query_key = str(row.get("query", "")).strip().lower()
        if not query_key or query_key in used_queries:
            continue
        selected.append(row)
        used_queries.add(query_key)
        if len(selected) == count:
            break
    if len(selected) != count:
        raise ValueError(f"Not enough {domain} rows: need {count}, got {len(selected)}")
    return selected


def _boundary_specs_for_counts(counts: dict[str, int]) -> list[BoundarySpec]:
    selected: list[BoundarySpec] = []
    for subclass, count in counts.items():
        matches = [spec for spec in BOUNDARY_CASE_SPECS if spec.subclass == subclass]
        if len(matches) < count:
            raise ValueError(f"Not enough boundary specs for {subclass}: need {count}, got {len(matches)}")
        selected.extend(matches[:count])
    return selected


def build_router_cases(*, profile: str) -> tuple[list[dict[str, Any]], list[dict[str, Any]], dict[str, Any]]:
    if profile not in {"smoke", "formal"}:
        raise ValueError(f"Unsupported profile: {profile}")
    counts = SMOKE_COUNTS if profile == "smoke" else FORMAL_COUNTS
    allowed_use = "smoke_diagnostic" if profile == "smoke" else "dev_diagnostic"

    main_rows = load_jsonl(MAIN_SOURCE)
    context_rows = load_jsonl(CONTEXT_SOURCE)
    used_queries: set[str] = set()
    cases: list[dict[str, Any]] = []

    direct_count = int(counts["direct_per_domain"])
    context_count = int(counts["context_per_domain"])
    for domain in DOMAINS:
        direct_rows = _select_by_domain(
            main_rows,
            domain=domain,
            count=direct_count,
            used_queries=used_queries,
        )
        for index, row in enumerate(direct_rows, start=1):
            cases.append(
                _source_case(
                    row,
                    case_id=f"aligned_router_{profile}_direct_{domain}_{index:03d}",
                    case_family_id=f"aligned_router_direct_{domain}",
                    category="direct_single_domain",
                    derivation_type="doc2dial_domain_label_direct_query",
                    allowed_use=allowed_use,
                )
            )

        context_rows_for_domain = _select_by_domain(
            context_rows,
            domain=domain,
            count=context_count,
            used_queries=used_queries,
        )
        for index, row in enumerate(context_rows_for_domain, start=1):
            case = _source_case(
                row,
                case_id=f"aligned_router_{profile}_context_{domain}_{index:03d}",
                case_family_id=f"aligned_router_context_{domain}",
                category="context_dependent_domain",
                derivation_type="doc2dial_domain_label_context_query",
                allowed_use=allowed_use,
            )
            case["difficulty_level"] = "L2"
            cases.append(case)

    boundary_specs = _boundary_specs_for_counts(counts["boundary"])  # type: ignore[arg-type]
    boundary_cases: list[dict[str, Any]] = []
    boundary_candidates: list[dict[str, Any]] = []
    subclass_seen: Counter[str] = Counter()
    for spec in boundary_specs:
        subclass_seen[spec.subclass] += 1
        suffix = f"{spec.subclass}_{subclass_seen[spec.subclass]:03d}"
        boundary_cases.append(
            _boundary_case(
                spec,
                case_id=f"aligned_router_{profile}_boundary_{suffix}",
                case_family_id=f"aligned_router_boundary_{spec.subclass}",
                split="dev",
                allowed_use=allowed_use,
            )
        )
        if profile == "formal":
            boundary_candidates.append(
                _boundary_case(
                    spec,
                    case_id=f"aligned_router_boundary_candidate_{suffix}",
                    case_family_id=f"aligned_router_boundary_{spec.subclass}",
                    split="boundary_candidate",
                    allowed_use="boundary_candidate",
                )
            )

    cases.extend(boundary_cases)
    manifest = build_manifest(cases, boundary_candidates, profile=profile)
    errors, stats = validate_router_cases(cases, profile=profile)
    manifest["validation"] = {"passed": not errors, "errors": errors, "stats": stats}
    if errors:
        raise ValueError("Router dataset validation failed:\n" + "\n".join(errors))
    return cases, boundary_candidates, manifest


def _expected_counts(profile: str) -> dict[str, Any]:
    counts = SMOKE_COUNTS if profile == "smoke" else FORMAL_COUNTS
    return {
        "total": 40 if profile == "smoke" else 120,
        "direct": int(counts["direct_per_domain"]) * len(DOMAINS),
        "context": int(counts["context_per_domain"]) * len(DOMAINS),
        "boundary": sum(counts["boundary"].values()),  # type: ignore[union-attr]
        "direct_per_domain": int(counts["direct_per_domain"]),
        "context_per_domain": int(counts["context_per_domain"]),
        "boundary_subclasses": dict(counts["boundary"]),  # type: ignore[arg-type]
    }


def _case_expected_domain(row: dict[str, Any]) -> str:
    expected_route = (row.get("label") or {}).get("expected_route") or {}
    domains = list(expected_route.get("domains") or [])
    if expected_route.get("should_fallback") or expected_route.get("should_clarify"):
        return ""
    return str(domains[0]) if domains else ""


def normalize_router_case(row: dict[str, Any]) -> dict[str, Any]:
    if row.get("schema_version") == "eval_case_v1":
        expected_route = (row.get("label") or {}).get("expected_route") or {}
        should_abstain = bool(expected_route.get("should_fallback")) or bool(
            expected_route.get("should_clarify")
        )
        return {
            "id": str(row["case_id"]),
            "query": str(row.get("query", "")),
            "dialog_history": list(row.get("dialog_history", []) or []),
            "expected_domain": _case_expected_domain(row),
            "should_abstain": should_abstain,
            "track": str(row.get("track", "")),
            "domain_set_id": str(row.get("domain_set_id", "")),
            "case_family_id": str(row.get("case_family_id", "")),
            "case_category": str(row.get("case_category", "")),
            "boundary_subclass": str(row.get("boundary_subclass", "")),
            "construction_method": str((row.get("construction") or {}).get("construction_method", "")),
            "label_strength": str(row.get("label_strength", "")),
            "source_ref": row.get("source", {}),
            "raw_case": row,
        }
    return {
        "id": str(row["id"]),
        "query": str(row.get("query", "")),
        "dialog_history": list(row.get("dialog_history", []) or []),
        "expected_domain": str(row.get("expected_domain", "")),
        "should_abstain": bool(row.get("should_abstain", False)),
        "track": str(row.get("track", "legacy_curated_runtime")),
        "domain_set_id": str(row.get("domain_set_id", "")),
        "case_family_id": "",
        "case_category": str(row.get("case_category", "")),
        "boundary_subclass": str(row.get("boundary_subclass", "")),
        "construction_method": str(row.get("construction_method", "")),
        "label_strength": str(row.get("label_strength", "")),
        "source_ref": row.get("source", {}),
        "raw_case": row,
    }


def validate_router_cases(
    rows: list[dict[str, Any]],
    *,
    profile: str | None = None,
) -> tuple[list[str], dict[str, Any]]:
    errors: list[str] = []
    stats: dict[str, Any] = {}
    ids: set[str] = set()
    queries: set[str] = set()
    class_counts: Counter[str] = Counter()
    direct_by_domain: Counter[str] = Counter()
    context_by_domain: Counter[str] = Counter()
    boundary_subclasses: Counter[str] = Counter()
    domain_counts: Counter[str] = Counter()
    split_counts: Counter[str] = Counter()
    construction_methods: Counter[str] = Counter()
    label_strengths: Counter[str] = Counter()

    required = {
        "schema_version",
        "case_id",
        "case_family_id",
        "eval_layer",
        "track",
        "domain_set_id",
        "domain",
        "split",
        "query",
        "dialog_history",
        "source",
        "construction",
        "qa",
        "label",
        "allowed_use",
        "forbidden_use",
    }
    for index, row in enumerate(rows, start=1):
        missing = sorted(required - set(row))
        case_id = str(row.get("case_id", f"row_{index}"))
        if missing:
            errors.append(f"{case_id}: missing required fields {missing}")
        if row.get("schema_version") != "eval_case_v1":
            errors.append(f"{case_id}: schema_version must be eval_case_v1")
        if row.get("eval_layer") != "router":
            errors.append(f"{case_id}: eval_layer must be router")
        if row.get("track") != TRACK:
            errors.append(f"{case_id}: track must be {TRACK}")
        if row.get("domain_set_id") != DOMAIN_SET_ID:
            errors.append(f"{case_id}: domain_set_id must be {DOMAIN_SET_ID}")
        domain = str(row.get("domain", ""))
        if domain not in {*DOMAINS, "fallback"}:
            errors.append(f"{case_id}: unsupported domain {domain}")
        if domain in {"irs", "medicare"}:
            errors.append(f"{case_id}: legacy domain leaked into aligned set")
        if str(row.get("split", "")) in {"hidden", "heldout"}:
            errors.append(f"{case_id}: hidden/heldout split is forbidden in D01")
        allowed_use = {str(item) for item in row.get("allowed_use", []) or []}
        forbidden_use = {str(item) for item in row.get("forbidden_use", []) or []}
        if "training" in allowed_use or "hidden" in allowed_use:
            errors.append(f"{case_id}: training/hidden must not be in allowed_use")
        if not {"training", "hidden"}.issubset(forbidden_use):
            errors.append(f"{case_id}: forbidden_use must include training and hidden")
        if case_id in ids:
            errors.append(f"{case_id}: duplicate case_id")
        ids.add(case_id)
        query_key = str(row.get("query", "")).strip().lower()
        if not query_key:
            errors.append(f"{case_id}: empty query")
        if query_key in queries:
            errors.append(f"{case_id}: duplicate query")
        queries.add(query_key)

        qa = row.get("qa") or {}
        for qa_key in ("label_checked", "duplicate_checked", "contamination_checked"):
            if qa.get(qa_key) is not True:
                errors.append(f"{case_id}: qa.{qa_key} must be true")

        category = str(row.get("case_category", ""))
        class_counts[category] += 1
        domain_counts[domain] += 1
        split_counts[str(row.get("split", ""))] += 1
        construction_methods[str((row.get("construction") or {}).get("construction_method", ""))] += 1
        label_strengths[str(row.get("label_strength", ""))] += 1
        if category == "direct_single_domain":
            direct_by_domain[domain] += 1
        if category == "context_dependent_domain":
            context_by_domain[domain] += 1
        if category == "boundary_or_fallback":
            subclass = str(row.get("boundary_subclass", ""))
            boundary_subclasses[subclass] += 1
            rubric = row.get("rubric") or {}
            if not rubric.get("why_expected_route_is_correct"):
                errors.append(f"{case_id}: boundary case missing rubric.why_expected_route_is_correct")
            if not rubric.get("why_other_domains_are_wrong"):
                errors.append(f"{case_id}: boundary case missing rubric.why_other_domains_are_wrong")

        normalized = normalize_router_case(row)
        expected_domain = str(normalized.get("expected_domain", ""))
        should_abstain = bool(normalized.get("should_abstain", False))
        if not should_abstain and expected_domain not in DOMAINS:
            errors.append(f"{case_id}: non-fallback router case must have one aligned expected domain")

    stats.update(
        {
            "case_count": len(rows),
            "class_counts": dict(sorted(class_counts.items())),
            "direct_by_domain": dict(sorted(direct_by_domain.items())),
            "context_by_domain": dict(sorted(context_by_domain.items())),
            "boundary_subclasses": dict(sorted(boundary_subclasses.items())),
            "domain_counts": dict(sorted(domain_counts.items())),
            "split_counts": dict(sorted(split_counts.items())),
            "construction_methods": dict(sorted(construction_methods.items())),
            "label_strengths": dict(sorted(label_strengths.items())),
        }
    )

    if profile in {"smoke", "formal"}:
        expected = _expected_counts(profile)
        if len(rows) != expected["total"]:
            errors.append(f"{profile}: expected {expected['total']} cases, got {len(rows)}")
        expected_classes = {
            "direct_single_domain": expected["direct"],
            "context_dependent_domain": expected["context"],
            "boundary_or_fallback": expected["boundary"],
        }
        if dict(class_counts) != expected_classes:
            errors.append(f"{profile}: class counts mismatch {dict(class_counts)} != {expected_classes}")
        for domain in DOMAINS:
            if direct_by_domain[domain] != expected["direct_per_domain"]:
                errors.append(
                    f"{profile}: direct count for {domain} must be {expected['direct_per_domain']}, got {direct_by_domain[domain]}"
                )
            if context_by_domain[domain] != expected["context_per_domain"]:
                errors.append(
                    f"{profile}: context count for {domain} must be {expected['context_per_domain']}, got {context_by_domain[domain]}"
                )
        if dict(boundary_subclasses) != expected["boundary_subclasses"]:
            errors.append(
                f"{profile}: boundary subclass counts mismatch {dict(boundary_subclasses)} != {expected['boundary_subclasses']}"
            )
    return errors, stats


def build_manifest(
    cases: list[dict[str, Any]],
    boundary_candidates: list[dict[str, Any]],
    *,
    profile: str,
) -> dict[str, Any]:
    class_counts = Counter(str(row.get("case_category", "")) for row in cases)
    domain_counts = Counter(str(row.get("domain", "")) for row in cases)
    boundary_subclasses = Counter(str(row.get("boundary_subclass", "")) for row in cases if row.get("boundary_subclass"))
    source_files = sorted({str((row.get("source") or {}).get("source_file", "")) for row in cases})
    return {
        "schema_version": "eval_dataset_manifest_v1",
        "dataset_id": f"aligned_router_eval_{profile}_v1",
        "created_at": CREATED_AT,
        "track": TRACK,
        "domain_set_id": DOMAIN_SET_ID,
        "eval_layer": "router",
        "profile": profile,
        "corpus_snapshot_id": CORPUS_SNAPSHOT_ID,
        "case_count": len(cases),
        "boundary_candidate_count": len(boundary_candidates),
        "domains": list(DOMAINS),
        "source_files": source_files,
        "class_distribution": dict(sorted(class_counts.items())),
        "domain_distribution": dict(sorted(domain_counts.items())),
        "boundary_subclass_distribution": dict(sorted(boundary_subclasses.items())),
        "construction_methods": dict(
            sorted(Counter(str((row.get("construction") or {}).get("construction_method", "")) for row in cases).items())
        ),
        "label_strengths": dict(sorted(Counter(str(row.get("label_strength", "")) for row in cases).items())),
        "heldout_or_hidden_involved": False,
        "allowed_claims": [
            "This dataset evaluates router domain/fallback decisions only.",
            "Doc2Dial-derived labels come from source domain membership.",
            "Codex-authored boundary cases are rubric-only and not dataset-native gold.",
        ],
        "disallowed_claims": [
            "This dataset measures retrieval hit rate.",
            "This dataset measures generation quality.",
            "Codex-authored boundary cases are hidden or training data.",
        ],
    }


def write_schema_doc(path: Path) -> None:
    content = """# Aligned Router Eval V1 Schema

Each row uses `schema_version = eval_case_v1` and `eval_layer = router`.

Required envelope fields:

- `case_id`
- `case_family_id`
- `eval_layer`
- `track = doc2dial_aligned_runtime`
- `domain_set_id = doc2dial_aligned_v1`
- `domain`
- `split`
- `case_category`
- `query`
- `dialog_history`
- `source`
- `construction`
- `qa`
- `label`
- `allowed_use`
- `forbidden_use`

Router label:

```json
{
  "label_type": "router_label_v1",
  "expected_route": {
    "route_mode": "single_domain",
    "domains": ["dmv"],
    "should_fallback": false,
    "should_clarify": false,
    "fallback_type": null
  },
  "acceptable_alternate_domains": [],
  "route_reason_tags": []
}
```

Formal D01 counts:

- `direct_single_domain`: 72, with 18 per aligned domain.
- `context_dependent_domain`: 24, with 6 per aligned domain.
- `boundary_or_fallback`: 24, with rubric-first Codex-authored labels.

Smoke D01 counts:

- `direct_single_domain`: 24, with 6 per aligned domain.
- `context_dependent_domain`: 8, with 2 per aligned domain.
- `boundary_or_fallback`: 8.

Hard boundaries:

- No `hidden` split.
- No `training` in `allowed_use`.
- `forbidden_use` must include both `training` and `hidden`.
- Legacy `irs` and `medicare` labels must not appear in aligned router cases.
- Router eval does not score retrieval hit or generation quality.
"""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


def write_outputs(
    *,
    smoke_path: Path,
    dev_path: Path,
    boundary_path: Path,
    manifest_path: Path,
    schema_path: Path,
) -> dict[str, Any]:
    smoke_cases, _, smoke_manifest = build_router_cases(profile="smoke")
    dev_cases, boundary_candidates, dev_manifest = build_router_cases(profile="formal")
    write_jsonl(smoke_path, smoke_cases)
    write_jsonl(dev_path, dev_cases)
    write_jsonl(boundary_path, boundary_candidates)
    write_schema_doc(schema_path)
    combined_manifest = {
        "schema_version": "aligned_router_eval_dataset_build_manifest_v1",
        "created_at": CREATED_AT,
        "track": TRACK,
        "domain_set_id": DOMAIN_SET_ID,
        "outputs": {
            "smoke_cases": str(smoke_path.relative_to(REPO_ROOT)),
            "dev_cases": str(dev_path.relative_to(REPO_ROOT)),
            "boundary_candidates": str(boundary_path.relative_to(REPO_ROOT)),
            "schema": str(schema_path.relative_to(REPO_ROOT)),
        },
        "smoke": smoke_manifest,
        "formal": dev_manifest,
    }
    write_json(manifest_path, combined_manifest)
    return combined_manifest


def main() -> None:
    parser = argparse.ArgumentParser(description="Build or inspect aligned router eval datasets.")
    subparsers = parser.add_subparsers(dest="command", required=True)

    build = subparsers.add_parser("build", help="Build D01 smoke and formal router datasets.")
    build.add_argument("--smoke-out", default="data/eval/aligned_router_eval_smoke_v1.jsonl")
    build.add_argument("--dev-out", default="data/eval/aligned_router_eval_dev_v1.jsonl")
    build.add_argument("--boundary-out", default="data/eval/aligned_router_eval_boundary_candidate_v1.jsonl")
    build.add_argument("--manifest-out", default="data/eval/aligned_router_eval_v1_manifest.json")
    build.add_argument("--schema-out", default="data/eval/aligned_router_eval_dev_v1_schema.md")

    inspect = subparsers.add_parser("inspect", help="Validate an aligned router eval dataset.")
    inspect.add_argument("path")
    inspect.add_argument("--profile", choices=["smoke", "formal", "none"], default="none")
    inspect.add_argument("--stats-out", default="")

    args = parser.parse_args()
    if args.command == "build":
        manifest = write_outputs(
            smoke_path=repo_path(args.smoke_out),
            dev_path=repo_path(args.dev_out),
            boundary_path=repo_path(args.boundary_out),
            manifest_path=repo_path(args.manifest_out),
            schema_path=repo_path(args.schema_out),
        )
        print(json.dumps(manifest["outputs"], ensure_ascii=False, indent=2, sort_keys=True))
        return

    rows = load_jsonl(repo_path(args.path))
    profile = None if args.profile == "none" else str(args.profile)
    errors, stats = validate_router_cases(rows, profile=profile)
    payload = {"path": args.path, "profile": profile or "none", "passed": not errors, "errors": errors, "stats": stats}
    if args.stats_out:
        write_json(repo_path(args.stats_out), payload)
    print(json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True))
    if errors:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
