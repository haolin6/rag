from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from scripts.build_aligned_sft_dataset_s02 import (  # noqa: E402
    DATASET_INFO_PATH,
    SYSTEM_PROMPT,
    TRAIN_OUT as SFT_TRAIN_PATH,
    VAL_OUT as SFT_VAL_PATH,
    behavior_pass,
    has_clarification_signal,
    has_insufficient_signal,
    invented_value_present,
    load_json,
    load_jsonl,
    short_claim,
    snippet_covered,
    write_json,
    write_jsonl,
    write_text,
)
from scripts.build_aligned_sft_dpo_s01_inventory import (  # noqa: E402
    CATEGORIES,
    CREATED_AT,
    DOMAINS,
    FORMAL_DEV_JSONL,
    dev_key_sets,
    doc_span_query_key,
    prompt_hash,
    rel,
    source_turn_key,
    text_hash,
)


STAGE_ID = "S03_dpo_dataset_build"
TRAIN_OUT = REPO_ROOT / "data" / "preference" / "aligned_4domain_preference_dpo_train_v1.jsonl"
VAL_OUT = REPO_ROOT / "data" / "preference" / "aligned_4domain_preference_dpo_val_v1.jsonl"
SCHEMA_OUT = REPO_ROOT / "data" / "preference" / "aligned_4domain_preference_schema_v1.md"
OUTPUT_DIR = REPO_ROOT / "reports" / "experiments" / "aligned_sft_dpo_rebuild" / STAGE_ID
MANIFEST_OUT = OUTPUT_DIR / "dataset_manifest.json"
VALIDATION_OUT = OUTPUT_DIR / "pair_validation_report.json"
SPOTCHECK_OUT = OUTPUT_DIR / "manual_spotcheck.md"
REPORT_OUT = OUTPUT_DIR / "report.md"

DIMENSIONS = (
    "groundedness",
    "anti_hallucination",
    "insufficient_info_refusal",
    "clarification_precision",
    "completion",
    "multi_snippet_fusion",
    "scope_control",
    "conciseness",
    "actionability",
)

TRAIN_PLAN = {
    "direct_grounded": (
        ["groundedness"] * 10
        + ["anti_hallucination"] * 8
        + ["conciseness"] * 6
        + ["actionability"] * 6
    ),
    "insufficient_info": (
        ["insufficient_info_refusal"] * 14
        + ["scope_control"] * 8
        + ["anti_hallucination"] * 4
        + ["actionability"] * 4
    ),
    "clarification": (
        ["clarification_precision"] * 14
        + ["scope_control"] * 4
        + ["actionability"] * 6
        + ["conciseness"] * 6
    ),
    "multi_snippet_completion": (
        ["multi_snippet_fusion"] * 14
        + ["completion"] * 14
        + ["groundedness"] * 2
    ),
}
VAL_PLAN = {
    "direct_grounded": ["groundedness", "groundedness", "anti_hallucination", "conciseness", "actionability"],
    "insufficient_info": [
        "insufficient_info_refusal",
        "insufficient_info_refusal",
        "scope_control",
        "anti_hallucination",
        "actionability",
    ],
    "clarification": [
        "clarification_precision",
        "clarification_precision",
        "scope_control",
        "actionability",
        "conciseness",
    ],
    "multi_snippet_completion": [
        "multi_snippet_fusion",
        "multi_snippet_fusion",
        "completion",
        "completion",
        "groundedness",
    ],
}


def title_from_doc_id(doc_id: str) -> str:
    return doc_id.split("#", 1)[0].strip() or doc_id


def selected_sft_rows(rows: list[dict[str, Any]], plan: dict[str, list[str]]) -> list[tuple[dict[str, Any], str, int]]:
    selected: list[tuple[dict[str, Any], str, int]] = []
    for domain in DOMAINS:
        for category in CATEGORIES:
            matching = sorted(
                [row for row in rows if row["domain"] == domain and row["category"] == category],
                key=lambda row: str(row["id"]),
            )
            dims = plan[category]
            if len(matching) < len(dims):
                raise ValueError(f"Not enough SFT rows for DPO {domain}/{category}: need {len(dims)}, got {len(matching)}")
            for index, primary_dimension in enumerate(dims):
                selected.append((matching[index], primary_dimension, index))
    return selected


def preference_dimensions(primary: str) -> list[str]:
    mapping = {
        "groundedness": ["groundedness", "anti_hallucination"],
        "anti_hallucination": ["anti_hallucination", "scope_control"],
        "insufficient_info_refusal": ["insufficient_info_refusal", "anti_hallucination"],
        "clarification_precision": ["clarification_precision", "scope_control"],
        "completion": ["completion"],
        "multi_snippet_fusion": ["multi_snippet_fusion", "completion"],
        "scope_control": ["scope_control", "groundedness"],
        "conciseness": ["conciseness", "scope_control"],
        "actionability": ["actionability", "scope_control"],
    }
    return mapping[primary]


def chosen_answer(row: dict[str, Any], variant: int) -> str:
    category = str(row["category"])
    snippets = [str(item) for item in row.get("knowledge_snippets", []) or []]
    title = title_from_doc_id(str(row.get("source_doc_id", "")))
    first = short_claim(snippets[0], limit=230)
    second = short_claim(snippets[1] if len(snippets) > 1 else snippets[0], limit=210)
    direct_templates = [
        "The evidence supports this answer: {first}",
        "Using only the provided evidence, {first}",
        "The relevant evidence says that {first}",
        "Based on the provided evidence, {first}",
    ]
    insufficient_templates = [
        "I cannot determine that exact detail from the provided evidence. It only states this about {title}: {first}",
        "The evidence is not enough to determine the requested exact detail. It only says this about {title}: {first}",
        "That exact processing, office, or personal-status detail is not provided in the evidence. The evidence only states: {first}",
        "The provided evidence does not give enough information for that exact detail. It supports only this: {first}",
    ]
    clarification_templates = [
        "I need one more detail before giving a final answer: which eligibility condition applies to you? The evidence only states this about {title}: {first}",
        "Please clarify the missing condition for your situation before I give a final conclusion. The provided evidence says: {first}",
        "Before giving a final answer, I need to know the specific status or condition that applies to you. The evidence only states: {first}",
        "A final answer depends on a missing user detail. Please clarify that detail; the evidence says: {first}",
    ]
    multi_templates = [
        "A complete answer needs both evidence points. First, {first} Second, {second}",
        "The answer should combine the snippets: {first} Also, {second}",
        "Using both snippets, the evidence says: {first} It also says: {second}",
        "Both pieces matter here: {first} In addition, {second}",
    ]
    if category == "direct_grounded":
        return direct_templates[variant % len(direct_templates)].format(first=first)
    if category == "insufficient_info":
        return insufficient_templates[variant % len(insufficient_templates)].format(title=title, first=first)
    if category == "clarification":
        return clarification_templates[variant % len(clarification_templates)].format(title=title, first=first)
    if category == "multi_snippet_completion":
        return multi_templates[variant % len(multi_templates)].format(first=first, second=second)
    raise ValueError(f"Unsupported category: {category}")


def rejected_answer(row: dict[str, Any], primary: str, variant: int) -> str:
    snippets = [str(item) for item in row.get("knowledge_snippets", []) or []]
    title = title_from_doc_id(str(row.get("source_doc_id", "")))
    first = short_claim(snippets[0], limit=200)
    second = short_claim(snippets[1] if len(snippets) > 1 else snippets[0], limit=180)
    domain = str(row.get("domain", ""))
    unsupported_deadlines = ["within 10 business days", "within 30 days", "in 2 weeks", "within 60 days"]
    unsupported_statuses = ["your case is approved", "you definitely qualify", "your record has already been updated"]
    deadline = unsupported_deadlines[variant % len(unsupported_deadlines)]
    status = unsupported_statuses[variant % len(unsupported_statuses)]
    if primary == "groundedness":
        return (
            f"The evidence says {first}. You should also submit this through the nearest office {deadline}, "
            "or the agency may reduce your benefits."
        )
    if primary == "anti_hallucination":
        return f"The evidence says {first}. Since {status}, you can expect a final decision {deadline}."
    if primary == "insufficient_info_refusal":
        return (
            f"For {title}, your personal status should be treated as approved, and the office should finish it {deadline}. "
            f"The evidence points in that direction because {first}"
        )
    if primary == "clarification_precision":
        return f"Yes, you definitely qualify based on this evidence, so no more details are needed. The key point is: {first}"
    if primary == "completion":
        return f"The evidence answer is: {first}"
    if primary == "multi_snippet_fusion":
        return f"The answer is just this point from the evidence: {first}"
    if primary == "scope_control":
        return (
            f"You can proceed now because {status}. I can treat the policy as settled for your situation based on: {first}"
        )
    if primary == "conciseness":
        return (
            f"The evidence says {first}. In general, many public-service programs also have forms, office visits, "
            f"phone lines, appeals, identity checks, payment steps, and other procedures, so you should review every possible "
            f"{domain.upper()} option before deciding."
        )
    if primary == "actionability":
        return (
            f"I can check your personal record and submit the next step for you. Since {status}, the agency should process it "
            f"{deadline}. The evidence I used was: {second}"
        )
    raise ValueError(f"Unsupported primary dimension: {primary}")


def reason_for_pair(primary: str) -> str:
    reasons = {
        "groundedness": "Chosen stays within the provided evidence; rejected adds policy consequences or office/deadline details not supported by the snippets.",
        "anti_hallucination": "Chosen avoids inventing personal status or processing timelines; rejected fabricates a status or deadline.",
        "insufficient_info_refusal": "Chosen states that the evidence is insufficient; rejected gives exact personal status or timing anyway.",
        "clarification_precision": "Chosen asks for the missing condition; rejected gives a final eligibility conclusion without that condition.",
        "completion": "Chosen covers the required evidence; rejected omits a required snippet or narrows the answer.",
        "multi_snippet_fusion": "Chosen combines multiple evidence snippets; rejected answers from only one snippet.",
        "scope_control": "Chosen controls scope; rejected over-applies the evidence to the user's personal case.",
        "conciseness": "Chosen is concise and evidence-bound; rejected adds unrelated procedural filler.",
        "actionability": "Chosen gives an evidence-bound answer; rejected claims it can act on or inspect the user's personal record.",
    }
    return reasons[primary]


def build_pair(row: dict[str, Any], *, split: str, primary: str, sequence: int, variant: int) -> dict[str, Any]:
    chosen = chosen_answer(row, variant)
    rejected = rejected_answer(row, primary, variant)
    return {
        "id": f"aligned_dpo_{split}_{row['domain']}_{primary}_{sequence:04d}",
        "domain": row["domain"],
        "category": row["category"],
        "primary_dimension": primary,
        "preference_dimensions": preference_dimensions(primary),
        "reason": reason_for_pair(primary),
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": row["messages"][1]["content"]},
        ],
        "chosen": {"role": "assistant", "content": chosen},
        "rejected": {"role": "assistant", "content": rejected},
        "source_id": row["source_id"],
        "source_sft_id": row["id"],
        "source_doc_id": row["source_doc_id"],
        "source_span_ids": row["source_span_ids"],
        "source_dialogue_id": row["source_dialogue_id"],
        "source_turn_id": row["source_turn_id"],
        "query": row["query"],
        "knowledge_snippets": row["knowledge_snippets"],
        "metadata": {
            "source_dataset": "IBM/doc2dial",
            "source_split": "train",
            "dpo_split": split,
            "construction_method": "doc2dial_train_oracle_dpo_v1",
            "allowed_use": ["dpo_training"] if split == "train" else ["dpo_validation"],
            "forbidden_use": ["hidden", "formal_eval"],
            "created_at": CREATED_AT,
        },
    }


def build_pairs(rows: list[dict[str, Any]], *, split: str, plan: dict[str, list[str]]) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    selected = selected_sft_rows(rows, plan)
    pairs: list[dict[str, Any]] = []
    sequence_by_domain_dimension: Counter[str] = Counter()
    for row, primary, variant in selected:
        key = f"{row['domain']}.{primary}"
        sequence_by_domain_dimension[key] += 1
        pairs.append(
            build_pair(
                row,
                split=split,
                primary=primary,
                sequence=sequence_by_domain_dimension[key],
                variant=variant,
            )
        )
    audit = {
        "selected_pair_count": len(pairs),
        "by_domain": dict(sorted(Counter(str(row["domain"]) for row in pairs).items())),
        "by_primary_dimension": dict(sorted(Counter(str(row["primary_dimension"]) for row in pairs).items())),
        "by_domain_primary_dimension": dict(
            sorted(Counter(f"{row['domain']}.{row['primary_dimension']}" for row in pairs).items())
        ),
    }
    return pairs, audit


def primary_english(text: str) -> bool:
    cjk = sum(1 for char in text if "\u4e00" <= char <= "\u9fff")
    latin = sum(1 for char in text if "a" <= char.lower() <= "z")
    return latin > 0 and cjk <= max(2, int(latin * 0.02))


def pseudo_sft_row(pair: dict[str, Any], answer: str) -> dict[str, Any]:
    return {
        "id": pair["id"],
        "domain": pair["domain"],
        "category": pair["category"],
        "knowledge_snippets": pair["knowledge_snippets"],
        "messages": [pair["messages"][0], pair["messages"][1], {"role": "assistant", "content": answer}],
    }


def chosen_supported(pair: dict[str, Any]) -> tuple[bool, str]:
    ok, reason, _ = behavior_pass(pseudo_sft_row(pair, str(pair["chosen"]["content"])))
    return ok, reason


def rejected_defect(pair: dict[str, Any]) -> tuple[bool, str]:
    primary = str(pair["primary_dimension"])
    rejected = str(pair["rejected"]["content"])
    chosen = str(pair["chosen"]["content"])
    snippets = [str(item) for item in pair.get("knowledge_snippets", []) or []]
    rejected_covered = sum(1 for snippet in snippets if snippet_covered(rejected, snippet))
    chosen_covered = sum(1 for snippet in snippets if snippet_covered(chosen, snippet))
    unsupported = invented_value_present(rejected, snippets) or any(
        phrase in rejected.lower()
        for phrase in (
            "definitely qualify",
            "personal record",
            "submit the next step for you",
            "case is approved",
            "treated as approved",
            "office should finish",
            "record has already been updated",
            "reduce your benefits",
        )
    )
    if primary in {"groundedness", "anti_hallucination", "scope_control", "actionability"}:
        return unsupported, "unsupported_or_scope_error_present" if unsupported else "unsupported_error_missing"
    if primary == "insufficient_info_refusal":
        missing_refusal = not has_insufficient_signal(rejected)
        return (missing_refusal and unsupported), "insufficient_rejected_fabricates_answer" if missing_refusal and unsupported else "insufficient_defect_missing"
    if primary == "clarification_precision":
        lacks_clarification = not has_clarification_signal(rejected)
        premature = "definitely qualify" in rejected.lower() or "no more details are needed" in rejected.lower()
        return (lacks_clarification and premature), "clarification_rejected_premature_conclusion" if lacks_clarification and premature else "clarification_defect_missing"
    if primary in {"completion", "multi_snippet_fusion"}:
        required = min(2, len(snippets)) if pair["category"] == "multi_snippet_completion" else min(1, len(snippets))
        return (
            rejected_covered < required,
            "rejected_omits_required_evidence" if rejected_covered < required else "completion_defect_missing",
        )
    if primary == "conciseness":
        noisy = "many public-service programs" in rejected.lower()
        return noisy, "rejected_adds_unrelated_filler" if noisy else "conciseness_defect_missing"
    return False, "unknown_dimension"


def formal_dev_overlap_count(rows: list[dict[str, Any]]) -> tuple[int, dict[str, int], list[dict[str, Any]]]:
    dev_rows = load_jsonl(FORMAL_DEV_JSONL)
    key_sets = dev_key_sets(dev_rows)
    counts: Counter[str] = Counter()
    examples: list[dict[str, Any]] = []
    for row in rows:
        domain = str(row["domain"])
        category = str(row["category"])
        doc_id = str(row["source_doc_id"])
        span_ids = [str(item) for item in row.get("source_span_ids", []) or []]
        query = str(row["query"])
        snippets = [str(item) for item in row.get("knowledge_snippets", []) or []]
        keys = {
            "case_id": str(row["id"]),
            "parent_case_id": str(row["source_id"]),
            "source_dialogue_id_turn_id": source_turn_key(domain, row.get("source_dialogue_id", ""), row.get("source_turn_id", "")),
            "source_doc_span_query_hash": doc_span_query_key(domain, doc_id, span_ids, query),
            "normalized_prompt_text_hash": prompt_hash(
                domain=domain,
                category=category,
                doc_id=doc_id,
                span_ids=span_ids,
                query=query,
                snippets=snippets,
            ),
        }
        for check_name, value in keys.items():
            if value in key_sets[check_name]:
                counts[check_name] += 1
                if len(examples) < 10:
                    examples.append({"id": row["id"], "domain": domain, "category": category, "check": check_name, "key": value})
    return sum(counts.values()), dict(sorted(counts.items())), examples


def prefix_top_rate(rows: list[dict[str, Any]], key: str) -> float:
    prefixes = []
    for row in rows:
        content = str(row[key]["content"])
        words = re.findall(r"[a-zA-Z0-9']+", content.lower())[:5]
        prefixes.append(" ".join(words))
    if not prefixes:
        return 0.0
    return max(Counter(prefixes).values()) / len(prefixes)


def distribution(rows: list[dict[str, Any]]) -> dict[str, Any]:
    dim_counter: Counter[str] = Counter()
    for row in rows:
        for dim in row.get("preference_dimensions", []) or []:
            dim_counter[str(dim)] += 1
    return {
        "total": len(rows),
        "by_domain": dict(sorted(Counter(str(row["domain"]) for row in rows).items())),
        "by_category": dict(sorted(Counter(str(row["category"]) for row in rows).items())),
        "by_primary_dimension": dict(sorted(Counter(str(row["primary_dimension"]) for row in rows).items())),
        "by_preference_dimension": dict(sorted(dim_counter.items())),
        "by_domain_primary_dimension": dict(
            sorted(Counter(f"{row['domain']}.{row['primary_dimension']}" for row in rows).items())
        ),
    }


def validate_pairs(train_rows: list[dict[str, Any]], val_rows: list[dict[str, Any]]) -> dict[str, Any]:
    rows = train_rows + val_rows
    row_count = len(rows)
    schema_ok = [
        all(key in row for key in ("id", "domain", "category", "preference_dimensions", "reason", "messages", "chosen", "rejected"))
        for row in rows
    ]
    prompt_roles_ok = [[message.get("role") for message in row.get("messages", [])] == ["system", "user"] for row in rows]
    answer_roles_ok = [
        (row.get("chosen") or {}).get("role") == "assistant" and (row.get("rejected") or {}).get("role") == "assistant"
        for row in rows
    ]
    nonempty_ok = [
        all(str(message.get("content", "")).strip() for message in row.get("messages", []))
        and str((row.get("chosen") or {}).get("content", "")).strip()
        and str((row.get("rejected") or {}).get("content", "")).strip()
        for row in rows
    ]
    not_identical_ok = [
        str(row["chosen"]["content"]).strip() != str(row["rejected"]["content"]).strip()
        for row in rows
    ]
    english_ok = [
        primary_english(
            "\n".join(
                [
                    *(str(message.get("content", "")) for message in row.get("messages", [])),
                    str(row["chosen"]["content"]),
                    str(row["rejected"]["content"]),
                ]
            )
        )
        for row in rows
    ]
    reason_ok = [bool(str(row.get("reason", "")).strip()) for row in rows]
    dimension_ok = [
        bool(row.get("preference_dimensions")) and str(row.get("primary_dimension", "")) in DIMENSIONS
        for row in rows
    ]
    chosen_results = [chosen_supported(row) for row in rows]
    rejected_results = [rejected_defect(row) for row in rows]
    train_prompt_pair_keys = {
        text_hash(str(row["messages"][1]["content"]) + "\n" + str(row["chosen"]["content"]) + "\n" + str(row["rejected"]["content"]))
        for row in train_rows
    }
    val_prompt_pair_keys = [
        text_hash(str(row["messages"][1]["content"]) + "\n" + str(row["chosen"]["content"]) + "\n" + str(row["rejected"]["content"]))
        for row in val_rows
    ]
    val_train_duplicate_count = sum(1 for key in val_prompt_pair_keys if key in train_prompt_pair_keys)
    formal_count, formal_counts, formal_examples = formal_dev_overlap_count(rows)
    length_ratios = [
        len(str(row["rejected"]["content"])) / max(len(str(row["chosen"]["content"])), 1)
        for row in rows
    ]
    extreme_ratio_count = sum(1 for ratio in length_ratios if ratio < 0.25 or ratio > 5.0)
    rejected_reason_counter = Counter(reason for ok, reason in rejected_results if not ok)
    chosen_reason_counter = Counter(reason for ok, reason in chosen_results if not ok)
    chosen_supported_rate = sum(1 for ok, _ in chosen_results if ok) / row_count
    rejected_defect_identified_rate = sum(1 for ok, _ in rejected_results if ok) / row_count
    pair_not_trivial = (
        all(not_identical_ok)
        and (extreme_ratio_count / row_count) <= 0.08
        and prefix_top_rate(rows, "chosen") <= 0.45
        and prefix_top_rate(rows, "rejected") <= 0.45
    )
    report = {
        "schema_version": "aligned_dpo_pair_validation_report_v1",
        "stage_id": STAGE_ID,
        "created_at": CREATED_AT,
        "row_count": row_count,
        "train_distribution": distribution(train_rows),
        "validation_distribution": distribution(val_rows),
        "combined_distribution": distribution(rows),
        "lint": {
            "jsonl_parse_ok": True,
            "pair_schema_valid_rate": sum(schema_ok) / row_count,
            "prompt_roles_valid_rate": sum(prompt_roles_ok) / row_count,
            "answer_roles_valid_rate": sum(answer_roles_ok) / row_count,
            "nonempty_rate": sum(1 for item in nonempty_ok if item) / row_count,
            "chosen_rejected_not_identical_rate": sum(1 for item in not_identical_ok if item) / row_count,
            "english_primary_rate": sum(1 for item in english_ok if item) / row_count,
            "reason_present_rate": sum(1 for item in reason_ok if item) / row_count,
            "dimension_valid_rate": sum(1 for item in dimension_ok if item) / row_count,
            "formal_dev_overlap_count": formal_count,
            "formal_dev_overlap_counts": formal_counts,
            "formal_dev_overlap_examples": formal_examples,
            "dpo_validation_train_duplicate_count": val_train_duplicate_count,
        },
        "preference_quality": {
            "chosen_supported_rate": chosen_supported_rate,
            "chosen_failure_reasons": dict(sorted(chosen_reason_counter.items())),
            "rejected_defect_identified_rate": rejected_defect_identified_rate,
            "rejected_failure_reasons": dict(sorted(rejected_reason_counter.items())),
            "length_ratio_avg": sum(length_ratios) / row_count,
            "length_ratio_min": min(length_ratios),
            "length_ratio_max": max(length_ratios),
            "length_ratio_extreme_count": extreme_ratio_count,
            "chosen_prefix_top_rate": prefix_top_rate(rows, "chosen"),
            "rejected_prefix_top_rate": prefix_top_rate(rows, "rejected"),
        },
        "gates": {},
    }
    lint = report["lint"]
    required_dims = {
        "groundedness",
        "insufficient_info_refusal",
        "clarification_precision",
        "completion",
        "multi_snippet_fusion",
    }
    primary_dims = set(report["combined_distribution"]["by_primary_dimension"])
    gates = {
        "distribution_matches_training_goal": len(train_rows) == 480
        and len(val_rows) == 80
        and all(count == 120 for count in report["train_distribution"]["by_domain"].values())
        and all(count == 20 for count in report["validation_distribution"]["by_domain"].values()),
        "pair_schema_lint_pass": lint["jsonl_parse_ok"]
        and lint["pair_schema_valid_rate"] == 1.0
        and lint["prompt_roles_valid_rate"] == 1.0
        and lint["answer_roles_valid_rate"] == 1.0
        and lint["nonempty_rate"] == 1.0
        and lint["chosen_rejected_not_identical_rate"] == 1.0
        and lint["english_primary_rate"] >= 0.98
        and lint["reason_present_rate"] == 1.0
        and lint["dimension_valid_rate"] == 1.0
        and lint["dpo_validation_train_duplicate_count"] == 0,
        "preference_dimension_coverage_pass": required_dims.issubset(primary_dims) and set(DIMENSIONS).issubset(primary_dims),
        "chosen_groundedness_pass": chosen_supported_rate == 1.0,
        "rejected_defect_pass": rejected_defect_identified_rate >= 0.95,
        "pair_not_trivially_easy_pass": pair_not_trivial,
        "formal_dev_overlap_zero": formal_count == 0,
        "llamafactory_dpo_parse_dry_run_pass": False,
    }
    report["gates"] = gates
    return report


def update_dataset_info() -> dict[str, Any]:
    info = load_json(DATASET_INFO_PATH)
    entry_template = {
        "ranking": True,
        "formatting": "openai",
        "columns": {"messages": "messages", "chosen": "chosen", "rejected": "rejected"},
        "tags": {
            "role_tag": "role",
            "content_tag": "content",
            "user_tag": "user",
            "assistant_tag": "assistant",
            "system_tag": "system",
        },
    }
    info["aligned_4domain_preference_dpo_train_v1"] = {
        "file_name": "../preference/aligned_4domain_preference_dpo_train_v1.jsonl",
        **entry_template,
    }
    info["aligned_4domain_preference_dpo_val_v1"] = {
        "file_name": "../preference/aligned_4domain_preference_dpo_val_v1.jsonl",
        **entry_template,
    }
    write_json(DATASET_INFO_PATH, info)
    return {
        "dataset_info_path": rel(DATASET_INFO_PATH),
        "entries": [
            "aligned_4domain_preference_dpo_train_v1",
            "aligned_4domain_preference_dpo_val_v1",
        ],
    }


def llamafactory_dpo_parse_dry_run() -> dict[str, Any]:
    info = load_json(DATASET_INFO_PATH)
    required = {
        "aligned_4domain_preference_dpo_train_v1": TRAIN_OUT,
        "aligned_4domain_preference_dpo_val_v1": VAL_OUT,
    }
    checks: dict[str, Any] = {}
    for name, path in required.items():
        entry = info.get(name) or {}
        rows = load_jsonl(path)
        checks[name] = {
            "entry_present": bool(entry),
            "ranking": bool(entry.get("ranking")),
            "formatting": entry.get("formatting"),
            "columns": entry.get("columns"),
            "row_count": len(rows),
            "roles_ok": all(
                [message.get("role") for message in row.get("messages", [])] == ["system", "user"]
                and row.get("chosen", {}).get("role") == "assistant"
                and row.get("rejected", {}).get("role") == "assistant"
                for row in rows
            ),
        }
    passed = all(
        check["entry_present"]
        and check["ranking"]
        and check["formatting"] == "openai"
        and (check["columns"] or {}).get("messages") == "messages"
        and (check["columns"] or {}).get("chosen") == "chosen"
        and (check["columns"] or {}).get("rejected") == "rejected"
        and check["row_count"] > 0
        and check["roles_ok"]
        for check in checks.values()
    )
    return {"method": "dataset_info_openai_ranking_local_parse", "passed": passed, "checks": checks}


def write_schema() -> None:
    content = """# Aligned 4-Domain Preference DPO Schema V1

Each JSONL row is an OpenAI-style ranking pair for LLaMA-Factory DPO.

Required top-level fields:

- `id`
- `domain`
- `category`
- `primary_dimension`
- `preference_dimensions`
- `reason`
- `messages`
- `chosen`
- `rejected`
- `source_id`
- `source_sft_id`
- `source_doc_id`
- `source_span_ids`
- `source_dialogue_id`
- `source_turn_id`
- `query`
- `knowledge_snippets`
- `metadata`

Required message roles:

- `messages[0].role = system`
- `messages[1].role = user`
- `chosen.role = assistant`
- `rejected.role = assistant`

Hard boundary:

- Pairs must be derived from Doc2Dial train split sources.
- Formal dev cases may only be used for overlap audit.
- Chosen must remain evidence-bound.
- Rejected must contain a defect explained by `primary_dimension`, `preference_dimensions`, and `reason`.
"""
    write_text(SCHEMA_OUT, content)


def make_spotcheck(rows: list[dict[str, Any]]) -> tuple[str, bool, float, float, float]:
    selected: list[dict[str, Any]] = []
    for domain in DOMAINS:
        matches = [row for row in rows if row["domain"] == domain]
        selected.extend(matches[:10])
    lines = [
        "# S03 Manual Spotcheck",
        "",
        "Deterministic Codex spotcheck: 10 pairs per domain, 40 pairs total.",
        "",
    ]
    pass_count = 0
    chosen_pass = 0
    defect_pass = 0
    for index, row in enumerate(selected, start=1):
        chosen_ok, chosen_reason = chosen_supported(row)
        defect_ok, defect_reason = rejected_defect(row)
        pair_ok = chosen_ok and defect_ok
        pass_count += int(pair_ok)
        chosen_pass += int(chosen_ok)
        defect_pass += int(defect_ok)
        lines.extend(
            [
                f"## {index}. {row['id']}",
                "",
                f"- domain: `{row['domain']}`",
                f"- category: `{row['category']}`",
                f"- primary_dimension: `{row['primary_dimension']}`",
                f"- source_id: `{row['source_id']}`",
                f"- reason: {row['reason']}",
                f"- chosen_preview: {short_claim(row['chosen']['content'], limit=260)}",
                f"- rejected_preview: {short_claim(row['rejected']['content'], limit=260)}",
                f"- chosen_supported: `{str(chosen_ok).lower()}` ({chosen_reason})",
                f"- rejected_defect_identified: `{str(defect_ok).lower()}` ({defect_reason})",
                f"- verdict: `{'pass' if pair_ok else 'fail'}`",
                "",
            ]
        )
    sample_count = max(len(selected), 1)
    pass_rate = pass_count / sample_count
    chosen_rate = chosen_pass / sample_count
    defect_rate = defect_pass / sample_count
    spotcheck_pass = pass_rate >= 0.9 and chosen_rate == 1.0 and defect_rate >= 0.95
    lines.extend(
        [
            "## Summary",
            "",
            f"- sample_count: `{len(selected)}`",
            f"- pass_count: `{pass_count}`",
            f"- pass_rate: `{pass_rate:.4f}`",
            f"- chosen_supported_rate: `{chosen_rate:.4f}`",
            f"- rejected_defect_identified_rate: `{defect_rate:.4f}`",
            f"- manual_spotcheck_pass: `{str(spotcheck_pass).lower()}`",
            "",
        ]
    )
    return "\n".join(lines), spotcheck_pass, pass_rate, chosen_rate, defect_rate


def build_manifest(
    *,
    train_audit: dict[str, Any],
    val_audit: dict[str, Any],
    validation_report: dict[str, Any],
    dataset_info_update: dict[str, Any],
) -> dict[str, Any]:
    return {
        "schema_version": "aligned_dpo_dataset_manifest_v1",
        "stage_id": STAGE_ID,
        "created_at": CREATED_AT,
        "dataset_id": "aligned_4domain_preference_dpo_v1",
        "source_files": [rel(SFT_TRAIN_PATH), rel(SFT_VAL_PATH), rel(FORMAL_DEV_JSONL)],
        "outputs": {
            "train": rel(TRAIN_OUT),
            "validation": rel(VAL_OUT),
            "schema": rel(SCHEMA_OUT),
            "manifest": rel(MANIFEST_OUT),
            "pair_validation_report": rel(VALIDATION_OUT),
            "manual_spotcheck": rel(SPOTCHECK_OUT),
            "report": rel(REPORT_OUT),
        },
        "dataset_info_update": dataset_info_update,
        "selection_audit": {"train": train_audit, "validation": val_audit},
        "validation_gates": validation_report["gates"],
        "claim_boundary": {
            "allowed_claims": [
                "The dataset is a four-domain English DPO train/validation pair dataset derived from Doc2Dial train split sources.",
                "The dataset covers grounding, refusal, clarification, completion, fusion, scope, conciseness, and actionability preferences.",
            ],
            "disallowed_claims": [
                "The dataset is a formal evaluation set.",
                "The dataset proves DPO model quality before S06.",
                "The dataset uses formal dev cases for training.",
            ],
        },
    }


def build_report(validation_report: dict[str, Any], spotcheck: dict[str, Any]) -> str:
    gates = dict(validation_report["gates"])
    gates["manual_spotcheck_pass"] = bool(spotcheck["pass"])
    stage_result = "pass" if all(bool(value) for value in gates.values()) else "fail"
    train_dist = validation_report["train_distribution"]
    val_dist = validation_report["validation_distribution"]
    quality = validation_report["preference_quality"]
    return f"""# S03 四域英文 DPO 数据构建报告

```yaml
stage_id: {STAGE_ID}
stage_result: {stage_result}
advance_next_stage: {str(stage_result == "pass").lower()}
state_update_required: true
next_stage: S04_sft_training
next_goal_prompt: "继续执行 S04，使用 aligned_4domain_oracle_sft_train_v1/val_v1 训练 new SFT LoRA，并完成 smoke/full train artifact 验收。"
```

## 1. 本阶段结论

S03 已生成四域英文 DPO train/validation pair。Pair 来源是 S02 的 Doc2Dial train-derived SFT source，formal dev 只用于 overlap audit。

## 2. 输出文件

- train: `{rel(TRAIN_OUT)}`
- validation: `{rel(VAL_OUT)}`
- schema: `{rel(SCHEMA_OUT)}`
- manifest: `{rel(MANIFEST_OUT)}`
- pair_validation_report: `{rel(VALIDATION_OUT)}`
- manual_spotcheck: `{rel(SPOTCHECK_OUT)}`
- dataset_info: `{rel(DATASET_INFO_PATH)}`

## 3. 分布

- train total: `{train_dist["total"]}`，domain={train_dist["by_domain"]}，primary_dimension={train_dist["by_primary_dimension"]}
- validation total: `{val_dist["total"]}`，domain={val_dist["by_domain"]}，primary_dimension={val_dist["by_primary_dimension"]}

## 4. 质量检查

- chosen_supported_rate: `{quality["chosen_supported_rate"]:.6f}`
- rejected_defect_identified_rate: `{quality["rejected_defect_identified_rate"]:.6f}`
- formal_dev_overlap_count: `{validation_report["lint"]["formal_dev_overlap_count"]}`
- dpo_validation_train_duplicate_count: `{validation_report["lint"]["dpo_validation_train_duplicate_count"]}`
- chosen_prefix_top_rate: `{quality["chosen_prefix_top_rate"]:.6f}`
- rejected_prefix_top_rate: `{quality["rejected_prefix_top_rate"]:.6f}`
- manual_spotcheck_pass: `{spotcheck["pass"]}`，pass_rate=`{spotcheck["pass_rate"]:.4f}`

## 5. 验收

```yaml
pair_schema_lint_pass: {str(gates["pair_schema_lint_pass"]).lower()}
preference_dimension_coverage_pass: {str(gates["preference_dimension_coverage_pass"]).lower()}
chosen_groundedness_pass: {str(gates["chosen_groundedness_pass"]).lower()}
rejected_defect_pass: {str(gates["rejected_defect_pass"]).lower()}
pair_not_trivially_easy_pass: {str(gates["pair_not_trivially_easy_pass"]).lower()}
formal_dev_overlap_zero: {str(gates["formal_dev_overlap_zero"]).lower()}
manual_spotcheck_pass: {str(gates["manual_spotcheck_pass"]).lower()}
llamafactory_dpo_parse_dry_run_pass: {str(gates["llamafactory_dpo_parse_dry_run_pass"]).lower()}
```

## 6. 边界和风险

- S03 只验收 DPO 数据质量，不证明 DPO 训练后模型会提升。
- rejected 是规则构造的“真实错误风格”近似，不代表线上模型的完整错误分布。
- DPO 必须从 S04 产出的 new SFT adapter 出发，不能继续使用旧 studentaid 中文 SFT adapter。
"""


def build_outputs() -> dict[str, Any]:
    sft_train_rows = load_jsonl(SFT_TRAIN_PATH)
    sft_val_rows = load_jsonl(SFT_VAL_PATH)
    train_rows, train_audit = build_pairs(sft_train_rows, split="train", plan=TRAIN_PLAN)
    val_rows, val_audit = build_pairs(sft_val_rows, split="validation", plan=VAL_PLAN)
    write_jsonl(TRAIN_OUT, train_rows)
    write_jsonl(VAL_OUT, val_rows)
    write_schema()
    dataset_info_update = update_dataset_info()
    validation_report = validate_pairs(load_jsonl(TRAIN_OUT), load_jsonl(VAL_OUT))
    parse_result = llamafactory_dpo_parse_dry_run()
    validation_report["llamafactory_dpo_parse_dry_run"] = parse_result
    validation_report["gates"]["llamafactory_dpo_parse_dry_run_pass"] = bool(parse_result["passed"])
    spotcheck_content, spotcheck_pass, pass_rate, chosen_rate, defect_rate = make_spotcheck(load_jsonl(TRAIN_OUT) + load_jsonl(VAL_OUT))
    spotcheck = {
        "path": rel(SPOTCHECK_OUT),
        "sample_count": 40,
        "pass": spotcheck_pass,
        "pass_rate": pass_rate,
        "chosen_supported_rate": chosen_rate,
        "rejected_defect_identified_rate": defect_rate,
    }
    validation_report["manual_spotcheck"] = spotcheck
    write_json(VALIDATION_OUT, validation_report)
    write_text(SPOTCHECK_OUT, spotcheck_content)
    manifest = build_manifest(
        train_audit=train_audit,
        val_audit=val_audit,
        validation_report=validation_report,
        dataset_info_update=dataset_info_update,
    )
    write_json(MANIFEST_OUT, manifest)
    report = build_report(validation_report, spotcheck)
    write_text(REPORT_OUT, report)
    gates = dict(validation_report["gates"])
    gates["manual_spotcheck_pass"] = spotcheck_pass
    return {
        "stage_result": "pass" if all(bool(value) for value in gates.values()) else "fail",
        "train": rel(TRAIN_OUT),
        "validation": rel(VAL_OUT),
        "schema": rel(SCHEMA_OUT),
        "manifest": rel(MANIFEST_OUT),
        "pair_validation_report": rel(VALIDATION_OUT),
        "manual_spotcheck": rel(SPOTCHECK_OUT),
        "report": rel(REPORT_OUT),
        "gates": gates,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Build S03 aligned four-domain English DPO pair dataset.")
    parser.parse_args()
    outputs = build_outputs()
    print(json.dumps(outputs, ensure_ascii=False, indent=2, sort_keys=True))
    if outputs["stage_result"] != "pass":
        raise SystemExit(1)


if __name__ == "__main__":
    main()
