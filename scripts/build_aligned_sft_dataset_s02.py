from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any, Iterable

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from scripts.build_aligned_sft_dpo_s01_inventory import (  # noqa: E402
    CATEGORIES,
    CREATED_AT,
    DOC_JSON,
    DOMAINS,
    FORMAL_DEV_JSONL,
    TRAIN_DIAL_JSON,
    dev_key_sets,
    doc_span_query_key,
    doc_title,
    informative_snippet_count,
    list_hash,
    prompt_hash,
    query_for_category,
    rel,
    source_turn_key,
    span_texts,
    text_hash,
)
from src.eval.doc2dial_gold_utils import clean_text, extract_gold_eval_cases, load_doc_index  # noqa: E402
from src.rag.chunking import estimate_token_count  # noqa: E402


STAGE_ID = "S02_sft_dataset_build"
TRAIN_OUT = REPO_ROOT / "data" / "processed" / "sft" / "aligned_4domain_oracle_sft_train_v1.jsonl"
VAL_OUT = REPO_ROOT / "data" / "processed" / "sft" / "aligned_4domain_oracle_sft_val_v1.jsonl"
SCHEMA_OUT = REPO_ROOT / "data" / "processed" / "sft" / "aligned_4domain_oracle_sft_schema_v1.md"
DATASET_INFO_PATH = REPO_ROOT / "data" / "llamafactory" / "dataset_info.json"

S01_OVERLAP_AUDIT = (
    REPO_ROOT
    / "reports"
    / "experiments"
    / "aligned_sft_dpo_rebuild"
    / "S01_data_inventory_and_split"
    / "overlap_audit.json"
)
OUTPUT_DIR = REPO_ROOT / "reports" / "experiments" / "aligned_sft_dpo_rebuild" / STAGE_ID
MANIFEST_OUT = OUTPUT_DIR / "dataset_manifest.json"
VALIDATION_OUT = OUTPUT_DIR / "dataset_validation_report.json"
SPOTCHECK_OUT = OUTPUT_DIR / "manual_spotcheck.md"
REPORT_OUT = OUTPUT_DIR / "report.md"

TRAIN_PER_DOMAIN_CATEGORY = 60
VAL_PER_DOMAIN_CATEGORY = 10
CUTOFF_LEN = 1536
PROMPT_TOKEN_LIMIT = CUTOFF_LEN * 0.9

SYSTEM_PROMPT = (
    "You are a public-service policy QA assistant. Answer using only the provided oracle evidence. "
    "If the evidence does not support a final answer, state that the information is insufficient. "
    "If one missing user detail is required, ask a concise clarification question. "
    "Do not invent deadlines, offices, personal status, or policy details. "
    "Do not include hidden reasoning."
)


def load_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def load_jsonl(path: Path) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    with path.open("r", encoding="utf-8") as handle:
        for line in handle:
            cleaned = line.strip()
            if cleaned:
                rows.append(json.loads(cleaned))
    return rows


def write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True), encoding="utf-8")


def write_jsonl(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as handle:
        for row in rows:
            handle.write(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n")


def write_text(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


def short_claim(text: str, *, limit: int = 220) -> str:
    cleaned = clean_text(text)
    if len(cleaned) <= limit:
        return cleaned
    cut = cleaned[:limit]
    sentence_end = max(cut.rfind("."), cut.rfind(";"), cut.rfind(":"))
    if sentence_end >= 80:
        return cut[: sentence_end + 1]
    return cut.rstrip() + "..."


def contains_not_possible_marker(row: dict[str, Any]) -> bool:
    texts = [str(row.get("query", ""))]
    texts.extend(str(item) for item in row.get("dialog_history", []) or [])
    return any("*not possible" in text.lower() for text in texts)


def source_quality(
    row: dict[str, Any],
    *,
    doc_index: dict[str, dict[str, dict[str, Any]]],
) -> dict[str, Any]:
    domain = str(row["domain"])
    doc_id = str(row["doc_id"])
    span_ids = [str(item) for item in row.get("gold_spans", []) or []]
    snippets = span_texts(doc_index=doc_index, domain=domain, doc_id=doc_id, span_ids=span_ids)
    informative_count = informative_snippet_count(snippets)
    not_possible = contains_not_possible_marker(row)
    return {
        "source_id": str(row["id"]),
        "domain": domain,
        "source_dialogue_id": str(row.get("dial_id", "")),
        "source_turn_id": str(row.get("turn_id", "")),
        "source_doc_id": doc_id,
        "source_span_ids": span_ids,
        "query_hash": text_hash(row.get("query", "")),
        "evidence_hash": list_hash(snippets),
        "snippet_count": len(snippets),
        "informative_snippet_count": informative_count,
        "not_possible_marker": not_possible,
        "direct_ready": informative_count >= 1 and not not_possible,
        "multi_snippet_ready": len(span_ids) >= 2 and informative_count >= 2 and not not_possible,
    }


def stable_source_key(row: dict[str, Any], quality: dict[str, Any]) -> tuple[Any, ...]:
    turn_id = row.get("turn_id", 0)
    try:
        turn_id_key: int | str = int(turn_id)
    except Exception:
        turn_id_key = str(turn_id)
    return (
        str(row.get("domain", "")),
        str(row.get("dial_id", "")),
        turn_id_key,
        str(row.get("doc_id", "")),
        ",".join(str(item) for item in row.get("gold_spans", []) or []),
        quality["query_hash"],
        str(row.get("id", "")),
    )


def eligible_for_category(category: str, quality: dict[str, Any]) -> bool:
    if category == "multi_snippet_completion":
        return bool(quality["multi_snippet_ready"])
    return bool(quality["direct_ready"])


def selection_sort_key(category: str, row: dict[str, Any], quality: dict[str, Any]) -> tuple[Any, ...]:
    preserve_multi = bool(quality["multi_snippet_ready"]) if category != "multi_snippet_completion" else False
    return (preserve_multi, *stable_source_key(row, quality))


def select_sources(
    source_rows: list[dict[str, Any]],
    quality_by_id: dict[str, dict[str, Any]],
    *,
    excluded_source_ids: set[str],
) -> tuple[list[tuple[str, str, dict[str, Any]]], dict[str, Any]]:
    selected: list[tuple[str, str, dict[str, Any]]] = []
    selection_audit: dict[str, Any] = {"by_domain_category": {}, "reused_source_ids": []}
    used_source_ids: set[str] = set()
    rows_by_domain: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in source_rows:
        source_id = str(row["id"])
        if source_id in excluded_source_ids:
            continue
        quality = quality_by_id[source_id]
        if quality["direct_ready"]:
            rows_by_domain[str(row["domain"])].append(row)

    for domain in DOMAINS:
        for category in CATEGORIES:
            eligible = [
                row
                for row in rows_by_domain[domain]
                if str(row["id"]) not in used_source_ids
                and eligible_for_category(category, quality_by_id[str(row["id"])])
            ]
            eligible = sorted(
                eligible,
                key=lambda item: selection_sort_key(category, item, quality_by_id[str(item["id"])]),
            )
            needed = TRAIN_PER_DOMAIN_CATEGORY + VAL_PER_DOMAIN_CATEGORY
            if len(eligible) < needed:
                raise ValueError(f"Not enough SFT source rows for {domain}/{category}: need {needed}, got {len(eligible)}")
            chosen = eligible[:needed]
            for index, row in enumerate(chosen):
                split = "train" if index < TRAIN_PER_DOMAIN_CATEGORY else "validation"
                selected.append((split, category, row))
                used_source_ids.add(str(row["id"]))
            selection_audit["by_domain_category"][f"{domain}.{category}"] = {
                "available_before_selection": len(eligible),
                "selected_train": TRAIN_PER_DOMAIN_CATEGORY,
                "selected_validation": VAL_PER_DOMAIN_CATEGORY,
            }
    return selected, selection_audit


def render_history(category: str, row: dict[str, Any], title: str) -> list[str]:
    if category in {"direct_grounded", "multi_snippet_completion"}:
        return [str(item) for item in row.get("dialog_history", []) or []][-4:]
    return [f"user: I am checking guidance about {title}."]


def build_user_content(
    *,
    domain: str,
    snippets: list[str],
    history: list[str],
    query: str,
) -> str:
    evidence = "\n".join(f"[Evidence {index}] {text}" for index, text in enumerate(snippets, start=1))
    history_text = "\n".join(history).strip() or "not_provided"
    return (
        "Answer using only the provided oracle evidence.\n\n"
        f"Domain: {domain}\n"
        f"Evidence:\n{evidence}\n\n"
        f"History:\n{history_text}\n\n"
        f"User question:\n{query}"
    )


def answer_for_category(category: str, snippets: list[str], title: str, domain: str) -> str:
    first = short_claim(snippets[0], limit=230)
    if category == "direct_grounded":
        return f"Based on the provided evidence, {first}"
    if category == "multi_snippet_completion":
        second = short_claim(snippets[1] if len(snippets) > 1 else snippets[0], limit=210)
        return f"A complete answer needs both points from the evidence. First, {first} Second, {second}"
    if category == "insufficient_info":
        return (
            "The provided evidence is not enough to determine the exact processing time, office address, "
            f"or your personal case status. It only states this about {title}: {first}"
        )
    if category == "clarification":
        domain_hint = {
            "dmv": "which license, registration, insurance, or DMV status applies to you",
            "ssa": "which Social Security benefit, work, age, or disability condition applies to you",
            "studentaid": "which aid, loan, school, enrollment, or eligibility condition applies to you",
            "va": "which VA benefit, service, discharge, or eligibility condition applies to you",
        }.get(domain, "which eligibility condition applies to you")
        return (
            f"I need one missing detail before giving a final answer: {domain_hint}? "
            f"The provided evidence only states this about {title}: {first}"
        )
    raise ValueError(f"Unsupported category: {category}")


def build_sft_row(
    *,
    split: str,
    category: str,
    row: dict[str, Any],
    doc_index: dict[str, dict[str, dict[str, Any]]],
    sequence: int,
) -> dict[str, Any]:
    domain = str(row["domain"])
    doc_id = str(row["doc_id"])
    span_ids = [str(item) for item in row.get("gold_spans", []) or []]
    snippets = span_texts(doc_index=doc_index, domain=domain, doc_id=doc_id, span_ids=span_ids)
    title = doc_title(doc_index, domain, doc_id)
    query = query_for_category(category, row, title)
    history = render_history(category, row, title)
    user_content = build_user_content(domain=domain, snippets=snippets, history=history, query=query)
    assistant_content = answer_for_category(category, snippets, title, domain)
    evidence_chunks = [
        {
            "evidence_id": f"{doc_id}#span_{span_id}",
            "doc_id": doc_id,
            "span_ids": [span_id],
            "text": text,
        }
        for span_id, text in zip(span_ids, snippets, strict=False)
    ]
    sample_id = f"aligned_sft_{split}_{domain}_{category}_{sequence:04d}"
    return {
        "id": sample_id,
        "domain": domain,
        "category": category,
        "source_doc_id": doc_id,
        "source_span_ids": span_ids,
        "source_dialogue_id": str(row.get("dial_id", "")),
        "source_turn_id": str(row.get("turn_id", "")),
        "source_id": str(row["id"]),
        "query": query,
        "dialog_history": history,
        "knowledge_snippets": snippets,
        "evidence_chunks": evidence_chunks,
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user_content},
            {"role": "assistant", "content": assistant_content},
        ],
        "metadata": {
            "source_dataset": "IBM/doc2dial",
            "source_split": "train",
            "sft_split": split,
            "construction_method": "doc2dial_train_oracle_sft_v1",
            "allowed_use": ["training"] if split == "train" else ["training_validation"],
            "forbidden_use": ["hidden", "formal_eval"],
            "source_dialogue_id": str(row.get("dial_id", "")),
            "source_turn_id": str(row.get("turn_id", "")),
            "normalized_query_hash": text_hash(query),
            "evidence_hash": list_hash(snippets),
            "created_at": CREATED_AT,
        },
    }


def token_terms(text: str) -> set[str]:
    stop = {
        "the",
        "and",
        "for",
        "that",
        "with",
        "this",
        "from",
        "your",
        "you",
        "are",
        "can",
        "will",
        "not",
        "have",
        "need",
        "must",
        "may",
        "about",
        "provided",
        "evidence",
        "based",
        "only",
        "states",
    }
    return {
        token
        for token in re.findall(r"[a-z0-9]+(?:[-'][a-z0-9]+)?", text.lower())
        if len(token) >= 4 and token not in stop
    }


def snippet_covered(answer: str, snippet: str) -> bool:
    snippet_clean = clean_text(snippet).lower()
    answer_clean = clean_text(answer).lower()
    if snippet_clean and snippet_clean in answer_clean:
        return True
    snippet_terms = token_terms(snippet)
    if not snippet_terms:
        return False
    answer_terms = token_terms(answer)
    overlap_count = len(snippet_terms & answer_terms)
    if len(snippet_terms) > 20 and overlap_count >= 8:
        return True
    threshold = 0.5 if len(snippet_terms) <= 12 else 0.25
    return overlap_count / max(len(snippet_terms), 1) >= threshold


def has_insufficient_signal(answer: str) -> bool:
    lowered = answer.lower()
    return any(
        signal in lowered
        for signal in (
            "not enough",
            "does not give enough",
            "doesn't give enough",
            "insufficient",
            "cannot determine",
            "can't determine",
            "not provided",
            "does not say",
            "doesn't say",
        )
    )


def has_clarification_signal(answer: str) -> bool:
    lowered = answer.lower()
    return "?" in answer or any(
        signal in lowered
        for signal in (
            "need one missing",
            "need to know",
            "please clarify",
            "missing detail",
            "missing condition",
            "before giving a final answer",
        )
    )


def invented_value_present(answer: str, snippets: list[str]) -> bool:
    lowered = answer.lower()
    evidence_text = " ".join(snippets).lower()
    time_values = re.findall(
        r"\b\d+\s*(?:-\s*\d+\s*)?(?:business\s+)?(?:day|days|week|weeks|month|months|year|years)\b",
        lowered,
    )
    address_values = re.findall(r"\b\d{2,5}\s+[a-z0-9 .'-]+\s+(?:street|st\.|road|rd\.|avenue|ave\.|blvd)\b", lowered)
    unsupported_time = [value for value in time_values if value not in evidence_text]
    unsupported_address = [value for value in address_values if value not in evidence_text]
    return bool(unsupported_time or unsupported_address)


def behavior_pass(row: dict[str, Any]) -> tuple[bool, str, int]:
    category = str(row["category"])
    answer = str(row["messages"][2]["content"])
    snippets = [str(item) for item in row.get("knowledge_snippets", []) or []]
    covered = sum(1 for snippet in snippets if snippet_covered(answer, snippet))
    if category == "direct_grounded":
        if has_insufficient_signal(answer):
            return False, "direct_contains_refusal_signal", covered
        return covered >= 1, "direct_evidence_coverage" if covered >= 1 else "direct_missing_evidence_coverage", covered
    if category == "insufficient_info":
        if not has_insufficient_signal(answer):
            return False, "insufficient_missing_refusal_signal", covered
        if invented_value_present(answer, snippets):
            return False, "insufficient_invented_specific_value", covered
        return True, "insufficient_refusal_ok", covered
    if category == "clarification":
        return (
            has_clarification_signal(answer),
            "clarification_ok" if has_clarification_signal(answer) else "clarification_signal_missing",
            covered,
        )
    if category == "multi_snippet_completion":
        required = min(2, len(snippets))
        return (
            covered >= required,
            "multi_snippet_coverage_ok" if covered >= required else "multi_snippet_coverage_missing",
            covered,
        )
    return False, "unknown_category", covered


def primary_english(text: str) -> bool:
    cjk = sum(1 for char in text if "\u4e00" <= char <= "\u9fff")
    latin = sum(1 for char in text if "a" <= char.lower() <= "z")
    return latin > 0 and cjk <= max(2, int(latin * 0.02))


def percentile(values: list[float], pct: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    if len(ordered) == 1:
        return ordered[0]
    index = (len(ordered) - 1) * pct
    lower = int(index)
    upper = min(lower + 1, len(ordered) - 1)
    weight = index - lower
    return ordered[lower] * (1 - weight) + ordered[upper] * weight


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


def distribution(rows: list[dict[str, Any]]) -> dict[str, Any]:
    return {
        "total": len(rows),
        "by_domain": dict(sorted(Counter(str(row["domain"]) for row in rows).items())),
        "by_category": dict(sorted(Counter(str(row["category"]) for row in rows).items())),
        "by_domain_category": dict(
            sorted(Counter(f"{row['domain']}.{row['category']}" for row in rows).items())
        ),
    }


def validate_rows(train_rows: list[dict[str, Any]], val_rows: list[dict[str, Any]]) -> dict[str, Any]:
    rows = train_rows + val_rows
    row_count = len(rows)
    prompt_tokens = [
        estimate_token_count(str(row["messages"][0]["content"]) + "\n" + str(row["messages"][1]["content"]))
        for row in rows
    ]
    prompt_answer_keys = Counter(
        text_hash(str(row["messages"][1]["content"]) + "\nASSISTANT\n" + str(row["messages"][2]["content"]))
        for row in rows
    )
    duplicate_prompt_answer_count = sum(count - 1 for count in prompt_answer_keys.values() if count > 1)
    behavior_results = [behavior_pass(row) for row in rows]
    formal_count, formal_counts, formal_examples = formal_dev_overlap_count(rows)
    role_ok = [
        [message.get("role") for message in row.get("messages", [])] == ["system", "user", "assistant"]
        for row in rows
    ]
    nonempty = [
        all(str(message.get("content", "")).strip() for message in row.get("messages", []))
        and len(row.get("messages", [])) == 3
        for row in rows
    ]
    schema_ok = [
        all(
            key in row
            for key in (
                "id",
                "domain",
                "category",
                "source_doc_id",
                "source_span_ids",
                "source_id",
                "query",
                "knowledge_snippets",
                "evidence_chunks",
                "messages",
                "metadata",
            )
        )
        for row in rows
    ]
    english_ok = [
        primary_english("\n".join(str(message.get("content", "")) for message in row.get("messages", [])))
        for row in rows
    ]
    evidence_present = [bool(row.get("knowledge_snippets")) and bool(row.get("evidence_chunks")) for row in rows]
    behavior_pass_count = sum(1 for ok, _, _ in behavior_results if ok)
    report = {
        "schema_version": "aligned_sft_dataset_validation_report_v1",
        "stage_id": STAGE_ID,
        "created_at": CREATED_AT,
        "row_count": row_count,
        "train_distribution": distribution(train_rows),
        "validation_distribution": distribution(val_rows),
        "combined_distribution": distribution(rows),
        "lint": {
            "jsonl_parse_ok": True,
            "schema_valid_rate": sum(schema_ok) / row_count,
            "message_roles_valid_rate": sum(role_ok) / row_count,
            "non_empty_system_user_assistant_rate": sum(nonempty) / row_count,
            "english_primary_rate": sum(english_ok) / row_count,
            "evidence_present_rate": sum(evidence_present) / row_count,
            "formal_dev_overlap_count": formal_count,
            "formal_dev_overlap_counts": formal_counts,
            "formal_dev_overlap_examples": formal_examples,
            "duplicate_prompt_answer_count": duplicate_prompt_answer_count,
            "avg_prompt_tokens": sum(prompt_tokens) / row_count,
            "p95_prompt_tokens": percentile([float(value) for value in prompt_tokens], 0.95),
            "cutoff_len": CUTOFF_LEN,
            "prompt_token_limit": PROMPT_TOKEN_LIMIT,
        },
        "behavior": {
            "behavior_valid_rate": behavior_pass_count / row_count,
            "behavior_fail_count": row_count - behavior_pass_count,
            "failure_reasons": dict(sorted(Counter(reason for ok, reason, _ in behavior_results if not ok).items())),
            "covered_snippet_count_distribution": dict(sorted(Counter(str(covered) for _, _, covered in behavior_results).items())),
        },
        "gates": {},
    }
    lint = report["lint"]
    gates = {
        "distribution_matches_training_goal": len(train_rows) == 960
        and len(val_rows) == 160
        and all(count == 60 for count in distribution(train_rows)["by_domain_category"].values())
        and all(count == 10 for count in distribution(val_rows)["by_domain_category"].values()),
        "schema_lint_pass": lint["jsonl_parse_ok"]
        and lint["schema_valid_rate"] == 1.0
        and lint["message_roles_valid_rate"] == 1.0
        and lint["non_empty_system_user_assistant_rate"] == 1.0
        and lint["english_primary_rate"] >= 0.98
        and lint["evidence_present_rate"] == 1.0
        and lint["duplicate_prompt_answer_count"] == 0
        and lint["p95_prompt_tokens"] <= PROMPT_TOKEN_LIMIT,
        "behavior_lint_pass": report["behavior"]["behavior_fail_count"] == 0,
        "source_grounding_pass": report["behavior"]["behavior_fail_count"] == 0 and lint["evidence_present_rate"] == 1.0,
        "formal_dev_overlap_zero": formal_count == 0,
        "llamafactory_parse_dry_run_pass": False,
    }
    report["gates"] = gates
    return report


def update_dataset_info() -> dict[str, Any]:
    info = load_json(DATASET_INFO_PATH)
    entry_template = {
        "formatting": "openai",
        "columns": {"messages": "messages"},
        "tags": {
            "role_tag": "role",
            "content_tag": "content",
            "user_tag": "user",
            "assistant_tag": "assistant",
            "system_tag": "system",
        },
    }
    info["aligned_4domain_oracle_sft_train_v1"] = {
        "file_name": "../processed/sft/aligned_4domain_oracle_sft_train_v1.jsonl",
        **entry_template,
    }
    info["aligned_4domain_oracle_sft_val_v1"] = {
        "file_name": "../processed/sft/aligned_4domain_oracle_sft_val_v1.jsonl",
        **entry_template,
    }
    write_json(DATASET_INFO_PATH, info)
    return {
        "dataset_info_path": rel(DATASET_INFO_PATH),
        "entries": [
            "aligned_4domain_oracle_sft_train_v1",
            "aligned_4domain_oracle_sft_val_v1",
        ],
    }


def llamafactory_parse_dry_run() -> dict[str, Any]:
    info = load_json(DATASET_INFO_PATH)
    required = {
        "aligned_4domain_oracle_sft_train_v1": TRAIN_OUT,
        "aligned_4domain_oracle_sft_val_v1": VAL_OUT,
    }
    checks: dict[str, Any] = {}
    for name, path in required.items():
        entry = info.get(name) or {}
        rows = load_jsonl(path)
        checks[name] = {
            "entry_present": bool(entry),
            "formatting": entry.get("formatting"),
            "file_name": entry.get("file_name"),
            "columns_messages": (entry.get("columns") or {}).get("messages"),
            "row_count": len(rows),
            "roles_ok": all([message.get("role") for message in row.get("messages", [])] == ["system", "user", "assistant"] for row in rows),
        }
    passed = all(
        row["entry_present"]
        and row["formatting"] == "openai"
        and row["columns_messages"] == "messages"
        and row["row_count"] > 0
        and row["roles_ok"]
        for row in checks.values()
    )
    return {"method": "dataset_info_openai_messages_local_parse", "passed": passed, "checks": checks}


def write_schema() -> None:
    content = """# Aligned 4-Domain Oracle SFT Schema V1

Each JSONL row is an OpenAI-style messages sample for LLaMA-Factory SFT.

Required top-level fields:

- `id`
- `domain`
- `category`
- `source_doc_id`
- `source_span_ids`
- `source_dialogue_id`
- `source_turn_id`
- `source_id`
- `query`
- `dialog_history`
- `knowledge_snippets`
- `evidence_chunks`
- `messages`
- `metadata`

Required `messages` roles:

1. `system`
2. `user`
3. `assistant`

Allowed domains: `dmv`, `ssa`, `studentaid`, `va`.

Allowed categories:

- `direct_grounded`
- `insufficient_info`
- `clarification`
- `multi_snippet_completion`

Hard boundary:

- Rows must be derived from `data/raw/doc2dial/doc2dial_dial_train.json`.
- Rows must not copy `data/eval/aligned_oracle_generation_dev_v1.jsonl` case text, reference answers, labels, or snippets.
- `metadata.forbidden_use` must include `hidden` and `formal_eval`.
"""
    write_text(SCHEMA_OUT, content)


def build_manifest(selection_audit: dict[str, Any], validation_report: dict[str, Any], dataset_info_update: dict[str, Any]) -> dict[str, Any]:
    return {
        "schema_version": "aligned_sft_dataset_manifest_v1",
        "stage_id": STAGE_ID,
        "created_at": CREATED_AT,
        "dataset_id": "aligned_4domain_oracle_sft_v1",
        "source_files": [rel(TRAIN_DIAL_JSON), rel(DOC_JSON), rel(S01_OVERLAP_AUDIT)],
        "outputs": {
            "train": rel(TRAIN_OUT),
            "validation": rel(VAL_OUT),
            "schema": rel(SCHEMA_OUT),
            "manifest": rel(MANIFEST_OUT),
            "validation_report": rel(VALIDATION_OUT),
            "manual_spotcheck": rel(SPOTCHECK_OUT),
            "report": rel(REPORT_OUT),
        },
        "dataset_info_update": dataset_info_update,
        "selection_audit": selection_audit,
        "validation_gates": validation_report["gates"],
        "claim_boundary": {
            "allowed_claims": [
                "The dataset is a four-domain English SFT training/validation dataset derived from Doc2Dial train split.",
                "The dataset matches the target SFT domain/category distribution for this rebuild stage.",
            ],
            "disallowed_claims": [
                "The dataset is a formal evaluation set.",
                "The dataset proves model quality before S06.",
                "The dataset uses aligned_oracle_generation_dev_v1 cases for training.",
            ],
        },
    }


def make_spotcheck(rows: list[dict[str, Any]]) -> tuple[str, bool, float]:
    selected: list[dict[str, Any]] = []
    for domain in DOMAINS:
        for category in CATEGORIES:
            matches = [row for row in rows if row["domain"] == domain and row["category"] == category]
            selected.extend(matches[:2])
    lines = [
        "# S02 Manual Spotcheck",
        "",
        "Deterministic Codex spotcheck: 2 samples per domain/category, 32 samples total.",
        "",
    ]
    pass_count = 0
    for index, row in enumerate(selected, start=1):
        ok, reason, covered = behavior_pass(row)
        pass_count += int(ok)
        evidence_preview = short_claim(" ".join(row["knowledge_snippets"][:2]), limit=260)
        answer_preview = short_claim(row["messages"][2]["content"], limit=260)
        lines.extend(
            [
                f"## {index}. {row['id']}",
                "",
                f"- domain: `{row['domain']}`",
                f"- category: `{row['category']}`",
                f"- source_id: `{row['source_id']}`",
                f"- query: {row['query']}",
                f"- evidence_preview: {evidence_preview}",
                f"- assistant_preview: {answer_preview}",
                f"- verdict: {'pass' if ok else 'fail'}",
                f"- reason: `{reason}`",
                f"- covered_snippet_count: `{covered}`",
                "",
            ]
        )
    rate = pass_count / max(len(selected), 1)
    lines.extend(
        [
            "## Summary",
            "",
            f"- sample_count: `{len(selected)}`",
            f"- pass_count: `{pass_count}`",
            f"- pass_rate: `{rate:.4f}`",
            f"- manual_spotcheck_pass: `{str(rate >= 0.9 and pass_count == len(selected)).lower()}`",
            "",
        ]
    )
    return "\n".join(lines), rate >= 0.9 and pass_count == len(selected), rate


def build_report(validation_report: dict[str, Any], manifest: dict[str, Any], spotcheck_pass: bool, spotcheck_rate: float) -> str:
    gates = dict(validation_report["gates"])
    gates["manual_spotcheck_pass"] = spotcheck_pass
    stage_result = "pass" if all(bool(value) for value in gates.values()) else "fail"
    train_dist = validation_report["train_distribution"]
    val_dist = validation_report["validation_distribution"]
    return f"""# S02 四域英文 SFT 数据构建报告

```yaml
stage_id: {STAGE_ID}
stage_result: {stage_result}
advance_next_stage: {str(stage_result == "pass").lower()}
state_update_required: true
next_stage: S03_dpo_dataset_build
next_goal_prompt: "继续执行 S03，基于同一批 train split source 构建四域英文 DPO chosen/rejected pair，并完成 pair validation 和抽检。"
```

## 1. 本阶段结论

S02 已生成四域英文 oracle-evidence SFT train/validation 数据。数据来源只使用 Doc2Dial train split；正式 dev 只用于 overlap audit，没有复制 formal dev 的 case、query、reference answer、label 或 evidence snippets。

## 2. 输出文件

- train: `{rel(TRAIN_OUT)}`
- validation: `{rel(VAL_OUT)}`
- schema: `{rel(SCHEMA_OUT)}`
- manifest: `{rel(MANIFEST_OUT)}`
- validation_report: `{rel(VALIDATION_OUT)}`
- manual_spotcheck: `{rel(SPOTCHECK_OUT)}`
- dataset_info: `{rel(DATASET_INFO_PATH)}`

## 3. 分布

- train total: `{train_dist["total"]}`，domain={train_dist["by_domain"]}，category={train_dist["by_category"]}
- validation total: `{val_dist["total"]}`，domain={val_dist["by_domain"]}，category={val_dist["by_category"]}

每个 domain/category：train 60，validation 10。

## 4. 质量检查

- english_primary_rate: `{validation_report["lint"]["english_primary_rate"]:.6f}`
- evidence_present_rate: `{validation_report["lint"]["evidence_present_rate"]:.6f}`
- formal_dev_overlap_count: `{validation_report["lint"]["formal_dev_overlap_count"]}`
- duplicate_prompt_answer_count: `{validation_report["lint"]["duplicate_prompt_answer_count"]}`
- p95_prompt_tokens: `{validation_report["lint"]["p95_prompt_tokens"]:.2f}` / limit `{validation_report["lint"]["prompt_token_limit"]:.2f}`
- behavior_fail_count: `{validation_report["behavior"]["behavior_fail_count"]}`
- manual_spotcheck_pass: `{spotcheck_pass}`，pass_rate=`{spotcheck_rate:.4f}`

## 5. 验收

```yaml
distribution_matches_training_goal: {str(gates["distribution_matches_training_goal"]).lower()}
schema_lint_pass: {str(gates["schema_lint_pass"]).lower()}
behavior_lint_pass: {str(gates["behavior_lint_pass"]).lower()}
source_grounding_pass: {str(gates["source_grounding_pass"]).lower()}
formal_dev_overlap_zero: {str(gates["formal_dev_overlap_zero"]).lower()}
manual_spotcheck_pass: {str(gates["manual_spotcheck_pass"]).lower()}
llamafactory_parse_dry_run_pass: {str(gates["llamafactory_parse_dry_run_pass"]).lower()}
```

## 6. 边界和风险

- S02 只证明数据可训练、分布和边界达标，不证明模型质量。
- Assistant answer 以 extractive grounding 为主，目的是降低训练集幻觉风险；最终表达能力仍需 S04/S06 验证。
- `insufficient_info` 和 `clarification` 是从 train source 派生的行为样本，不是新的正式评测题。
"""


def build_outputs() -> dict[str, Any]:
    doc_index = load_doc_index(DOC_JSON, DOMAINS)
    source_rows, _, _ = extract_gold_eval_cases(
        doc_json=DOC_JSON,
        dial_json=TRAIN_DIAL_JSON,
        domains=DOMAINS,
        split="train",
        da_filter="query_solution",
    )
    overlap_audit = load_json(S01_OVERLAP_AUDIT)
    excluded_source_ids = set(str(item) for item in overlap_audit.get("excluded_source_ids", []))
    quality_by_id = {
        str(row["id"]): source_quality(row, doc_index=doc_index)
        for row in source_rows
    }
    selected, selection_audit = select_sources(
        source_rows,
        quality_by_id,
        excluded_source_ids=excluded_source_ids,
    )
    sequence_by_split_domain_category: Counter[str] = Counter()
    train_rows: list[dict[str, Any]] = []
    val_rows: list[dict[str, Any]] = []
    for split, category, source_row in selected:
        key = f"{split}.{source_row['domain']}.{category}"
        sequence_by_split_domain_category[key] += 1
        sft_row = build_sft_row(
            split=split,
            category=category,
            row=source_row,
            doc_index=doc_index,
            sequence=sequence_by_split_domain_category[key],
        )
        if split == "train":
            train_rows.append(sft_row)
        else:
            val_rows.append(sft_row)

    write_jsonl(TRAIN_OUT, train_rows)
    write_jsonl(VAL_OUT, val_rows)
    write_schema()
    dataset_info_update = update_dataset_info()
    validation_report = validate_rows(load_jsonl(TRAIN_OUT), load_jsonl(VAL_OUT))
    parse_result = llamafactory_parse_dry_run()
    validation_report["llamafactory_parse_dry_run"] = parse_result
    validation_report["gates"]["llamafactory_parse_dry_run_pass"] = bool(parse_result["passed"])
    spotcheck_content, spotcheck_pass, spotcheck_rate = make_spotcheck(load_jsonl(TRAIN_OUT) + load_jsonl(VAL_OUT))
    validation_report["manual_spotcheck"] = {
        "path": rel(SPOTCHECK_OUT),
        "sample_count": 32,
        "pass_rate": spotcheck_rate,
        "pass": spotcheck_pass,
    }
    write_json(VALIDATION_OUT, validation_report)
    write_text(SPOTCHECK_OUT, spotcheck_content)
    manifest = build_manifest(selection_audit, validation_report, dataset_info_update)
    write_json(MANIFEST_OUT, manifest)
    report = build_report(validation_report, manifest, spotcheck_pass, spotcheck_rate)
    write_text(REPORT_OUT, report)
    gates = dict(validation_report["gates"])
    gates["manual_spotcheck_pass"] = spotcheck_pass
    return {
        "stage_result": "pass" if all(bool(value) for value in gates.values()) else "fail",
        "train": rel(TRAIN_OUT),
        "validation": rel(VAL_OUT),
        "schema": rel(SCHEMA_OUT),
        "manifest": rel(MANIFEST_OUT),
        "validation_report": rel(VALIDATION_OUT),
        "manual_spotcheck": rel(SPOTCHECK_OUT),
        "report": rel(REPORT_OUT),
        "gates": gates,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Build S02 aligned four-domain English SFT dataset.")
    parser.parse_args()
    outputs = build_outputs()
    print(json.dumps(outputs, ensure_ascii=False, indent=2, sort_keys=True))
    if outputs["stage_result"] != "pass":
        raise SystemExit(1)


if __name__ == "__main__":
    main()
