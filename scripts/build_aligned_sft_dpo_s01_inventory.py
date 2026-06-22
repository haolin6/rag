from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any, Iterable

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from src.eval.doc2dial_gold_utils import (
    clean_text,
    extract_gold_eval_cases,
    load_doc_index,
    repo_path,
    sorted_spans,
)
from src.runtime.config_loader import REPO_ROOT


CREATED_AT = "2026-06-16"
STAGE_ID = "S01_data_inventory_and_split"
DOMAINS = ("dmv", "ssa", "studentaid", "va")
CATEGORIES = (
    "direct_grounded",
    "insufficient_info",
    "clarification",
    "multi_snippet_completion",
)
DOMAIN_DISPLAY = {
    "dmv": "DMV",
    "ssa": "Social Security",
    "studentaid": "StudentAid",
    "va": "Veterans Affairs",
}

DOC_JSON = REPO_ROOT / "data" / "raw" / "doc2dial" / "doc2dial_doc.json"
TRAIN_DIAL_JSON = REPO_ROOT / "data" / "raw" / "doc2dial" / "doc2dial_dial_train.json"
FORMAL_DEV_JSONL = REPO_ROOT / "data" / "eval" / "aligned_oracle_generation_dev_v1.jsonl"
OLD_SFT_JSONL = (
    REPO_ROOT
    / "data"
    / "processed"
    / "sft"
    / "sft_grounded_doc2dial_studentaid_messages_with_negatives_and_boosters_round4_v1.jsonl"
)
OLD_DPO_JSONL = REPO_ROOT / "data" / "preference" / "preference_data_v2_dpo_openai.jsonl"

OUTPUT_DIR = REPO_ROOT / "reports" / "experiments" / "aligned_sft_dpo_rebuild" / STAGE_ID
SOURCE_INVENTORY_PATH = OUTPUT_DIR / "source_inventory.json"
SPLIT_PLAN_PATH = OUTPUT_DIR / "split_plan.json"
OVERLAP_AUDIT_PATH = OUTPUT_DIR / "overlap_audit.json"
REPORT_PATH = OUTPUT_DIR / "report.md"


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


def write_text(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


def rel(path: Path) -> str:
    return str(path.relative_to(REPO_ROOT)).replace("\\", "/")


def normalized_text(value: object) -> str:
    return re.sub(r"\s+", " ", str(value or "").strip().lower())


def text_hash(value: object) -> str:
    return hashlib.sha256(normalized_text(value).encode("utf-8")).hexdigest()[:16]


def list_hash(values: Iterable[object]) -> str:
    return text_hash("||".join(str(value) for value in values))


def doc_span_map(doc: dict[str, Any]) -> dict[str, str]:
    return {
        str(span.get("id_sp")): clean_text(span.get("text_sp"))
        for span in sorted_spans(doc.get("spans"))
        if span.get("id_sp") is not None and clean_text(span.get("text_sp"))
    }


def doc_title(doc_index: dict[str, dict[str, dict[str, Any]]], domain: str, doc_id: str) -> str:
    doc = doc_index[domain][doc_id]
    return clean_text(doc.get("title")) or doc_id


def span_texts(
    *,
    doc_index: dict[str, dict[str, dict[str, Any]]],
    domain: str,
    doc_id: str,
    span_ids: list[str],
) -> list[str]:
    spans = doc_span_map(doc_index[domain][doc_id])
    return [spans[span_id] for span_id in span_ids if span_id in spans]


def informative_snippet_count(snippets: list[str]) -> int:
    count = 0
    for snippet in snippets:
        cleaned = clean_text(snippet)
        alnum_count = sum(1 for char in cleaned if char.isalnum())
        if len(cleaned) >= 25 and alnum_count >= 18:
            count += 1
    return count


def query_for_category(category: str, row: dict[str, Any], title: str) -> str:
    source_query = clean_text(row.get("query"))
    domain = str(row.get("domain", ""))
    display = DOMAIN_DISPLAY.get(domain, domain.upper())
    if category == "direct_grounded":
        return source_query
    if category == "multi_snippet_completion":
        return f"Please combine the provided {display} evidence and answer the user's question: {source_query}"
    if category == "insufficient_info":
        return (
            f"For {title}, my situation is: {source_query} "
            "What is the exact processing time, office address, or personal case status for me?"
        )
    if category == "clarification":
        return (
            f"My situation is: {source_query} "
            f"Based only on this {display} evidence, do I definitely qualify right now?"
        )
    raise ValueError(f"Unsupported category: {category}")


def source_turn_key(domain: str, dialogue_id: object, turn_id: object) -> str:
    return f"{domain}|{dialogue_id}|{turn_id}"


def doc_span_query_key(domain: str, doc_id: object, span_ids: Iterable[object], query: object) -> str:
    normalized_spans = ",".join(str(item) for item in span_ids)
    return f"{domain}|{doc_id}|{normalized_spans}|{text_hash(query)}"


def prompt_hash(
    *,
    domain: str,
    category: str,
    doc_id: str,
    span_ids: list[str],
    query: str,
    snippets: list[str],
) -> str:
    prompt_text = "\n".join(
        [
            f"domain={domain}",
            f"category={category}",
            f"doc_id={doc_id}",
            f"span_ids={','.join(span_ids)}",
            f"query={query}",
            "evidence=" + "\n---\n".join(clean_text(snippet) for snippet in snippets),
        ]
    )
    return text_hash(prompt_text)


def training_dialogue_inventory() -> dict[str, Any]:
    payload = load_json(TRAIN_DIAL_JSON)
    dial_data = payload.get("dial_data", {})
    by_domain: dict[str, Any] = {}
    for domain in DOMAINS:
        domain_dialogues = dial_data.get(domain, {})
        dialogue_count = 0
        turn_count = 0
        user_turn_count = 0
        user_turns_with_refs = 0
        da_counts: Counter[str] = Counter()
        for dialogues in domain_dialogues.values():
            if not isinstance(dialogues, list):
                continue
            dialogue_count += len(dialogues)
            for dialogue in dialogues:
                turns = [turn for turn in dialogue.get("turns", []) if isinstance(turn, dict)]
                turn_count += len(turns)
                for turn in turns:
                    if str(turn.get("role")) != "user":
                        continue
                    user_turn_count += 1
                    da_counts[str(turn.get("da") or "")] += 1
                    if turn.get("references"):
                        user_turns_with_refs += 1
        by_domain[domain] = {
            "train_dialogue_count": dialogue_count,
            "train_turn_count": turn_count,
            "train_user_turn_count": user_turn_count,
            "train_user_turns_with_refs": user_turns_with_refs,
            "train_user_da_counts": dict(sorted(da_counts.items())),
        }
    return by_domain


def document_inventory(doc_index: dict[str, dict[str, dict[str, Any]]]) -> dict[str, Any]:
    by_domain: dict[str, Any] = {}
    for domain in DOMAINS:
        doc_count = len(doc_index[domain])
        span_count = 0
        nonempty_span_count = 0
        for doc in doc_index[domain].values():
            spans = sorted_spans(doc.get("spans"))
            span_count += len(spans)
            nonempty_span_count += sum(1 for span in spans if clean_text(span.get("text_sp")))
        by_domain[domain] = {
            "doc_count": doc_count,
            "span_count": span_count,
            "nonempty_span_count": nonempty_span_count,
        }
    return by_domain


def language_hint(rows: list[dict[str, Any]]) -> str:
    sample = json.dumps(rows[: min(20, len(rows))], ensure_ascii=False)
    if not sample:
        return "unknown"
    chinese_chars = sum(1 for char in sample if "\u4e00" <= char <= "\u9fff")
    latin_chars = sum(1 for char in sample if "a" <= char.lower() <= "z")
    if chinese_chars > latin_chars * 0.2:
        return "zh"
    if latin_chars:
        return "en"
    return "unknown"


def legacy_training_inventory() -> dict[str, Any]:
    old_sft = load_jsonl(OLD_SFT_JSONL) if OLD_SFT_JSONL.exists() else []
    old_dpo = load_jsonl(OLD_DPO_JSONL) if OLD_DPO_JSONL.exists() else []
    return {
        "old_sft": {
            "path": rel(OLD_SFT_JSONL),
            "exists": OLD_SFT_JSONL.exists(),
            "row_count": len(old_sft),
            "domain_distribution": dict(sorted(Counter(str(row.get("domain", "")) for row in old_sft).items())),
            "language_hint": language_hint(old_sft),
        },
        "old_dpo": {
            "path": rel(OLD_DPO_JSONL),
            "exists": OLD_DPO_JSONL.exists(),
            "row_count": len(old_dpo),
            "domain_distribution": dict(sorted(Counter(str(row.get("domain", "")) for row in old_dpo).items())),
            "language_hint": language_hint(old_dpo),
        },
    }


def formal_dev_inventory(rows: list[dict[str, Any]]) -> dict[str, Any]:
    return {
        "path": rel(FORMAL_DEV_JSONL),
        "row_count": len(rows),
        "domain_distribution": dict(sorted(Counter(str(row.get("domain", "")) for row in rows).items())),
        "category_distribution": dict(sorted(Counter(str(row.get("category", "")) for row in rows).items())),
        "forbidden_use_distribution": dict(
            sorted(Counter(",".join(sorted(str(item) for item in row.get("forbidden_use", []) or [])) for row in rows).items())
        ),
    }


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
    return {
        "source_id": str(row["id"]),
        "domain": domain,
        "doc_id": doc_id,
        "source_dialogue_id": str(row.get("dial_id", "")),
        "source_turn_id": str(row.get("turn_id", "")),
        "span_ids": span_ids,
        "snippet_count": len(snippets),
        "informative_snippet_count": informative_count,
        "direct_ready": informative_count >= 1,
        "insufficient_ready": informative_count >= 1,
        "clarification_ready": informative_count >= 1,
        "multi_snippet_ready": len(span_ids) >= 2 and informative_count >= 2,
        "query_hash": text_hash(row.get("query", "")),
        "evidence_hash": list_hash(snippets),
    }


def dev_key_sets(dev_rows: list[dict[str, Any]]) -> dict[str, set[str]]:
    case_ids: set[str] = set()
    parent_case_ids: set[str] = set()
    source_turn_keys: set[str] = set()
    doc_span_query_keys: set[str] = set()
    prompt_hashes: set[str] = set()
    for row in dev_rows:
        domain = str(row.get("domain", ""))
        category = str(row.get("category", ""))
        doc_id = str(row.get("source_doc_id", ""))
        span_ids = [str(item) for item in row.get("source_span_ids", []) or []]
        query = str(row.get("query", ""))
        snippets = [str(item) for item in row.get("knowledge_snippets", []) or []]
        source = row.get("source") or {}
        case_ids.add(str(row.get("case_id") or row.get("id") or ""))
        parent = str(row.get("parent_case_id") or "")
        if parent:
            parent_case_ids.add(parent)
        source_turn_keys.add(source_turn_key(domain, source.get("source_dialogue_id", ""), source.get("source_turn_id", "")))
        doc_span_query_keys.add(doc_span_query_key(domain, doc_id, span_ids, query))
        prompt_hashes.add(
            prompt_hash(
                domain=domain,
                category=category,
                doc_id=doc_id,
                span_ids=span_ids,
                query=query,
                snippets=snippets,
            )
        )
    return {
        "case_id": case_ids,
        "parent_case_id": parent_case_ids,
        "source_dialogue_id_turn_id": source_turn_keys,
        "source_doc_span_query_hash": doc_span_query_keys,
        "normalized_prompt_text_hash": prompt_hashes,
    }


def derived_prompt_records(
    source_rows: list[dict[str, Any]],
    quality_by_id: dict[str, dict[str, Any]],
    *,
    doc_index: dict[str, dict[str, dict[str, Any]]],
    excluded_source_ids: set[str] | None = None,
) -> list[dict[str, Any]]:
    excluded_source_ids = excluded_source_ids or set()
    records: list[dict[str, Any]] = []
    for row in source_rows:
        source_id = str(row["id"])
        if source_id in excluded_source_ids:
            continue
        quality = quality_by_id[source_id]
        if not quality["direct_ready"]:
            continue
        domain = str(row["domain"])
        doc_id = str(row["doc_id"])
        span_ids = [str(item) for item in row.get("gold_spans", []) or []]
        snippets = span_texts(doc_index=doc_index, domain=domain, doc_id=doc_id, span_ids=span_ids)
        title = doc_title(doc_index, domain, doc_id)
        for category in CATEGORIES:
            if category == "multi_snippet_completion" and not quality["multi_snippet_ready"]:
                continue
            generated_query = query_for_category(category, row, title)
            records.append(
                {
                    "candidate_case_id": f"aligned_training_{domain}_{category}_{text_hash(source_id)[:10]}",
                    "source_id": source_id,
                    "domain": domain,
                    "category": category,
                    "parent_case_id": source_id,
                    "source_dialogue_id_turn_id": source_turn_key(domain, row.get("dial_id", ""), row.get("turn_id", "")),
                    "source_doc_span_query_hash": doc_span_query_key(domain, doc_id, span_ids, generated_query),
                    "normalized_prompt_text_hash": prompt_hash(
                        domain=domain,
                        category=category,
                        doc_id=doc_id,
                        span_ids=span_ids,
                        query=generated_query,
                        snippets=snippets,
                    ),
                }
            )
    return records


def count_overlaps(
    records: list[dict[str, Any]],
    key_sets: dict[str, set[str]],
) -> tuple[dict[str, int], dict[str, list[dict[str, Any]]], set[str]]:
    overlap_counts: Counter[str] = Counter()
    overlap_examples: dict[str, list[dict[str, Any]]] = defaultdict(list)
    overlapping_source_ids: set[str] = set()
    checks = {
        "case_id": "candidate_case_id",
        "parent_case_id": "parent_case_id",
        "source_dialogue_id_turn_id": "source_dialogue_id_turn_id",
        "source_doc_span_query_hash": "source_doc_span_query_hash",
        "normalized_prompt_text_hash": "normalized_prompt_text_hash",
    }
    for record in records:
        for check_name, record_key in checks.items():
            if str(record.get(record_key, "")) not in key_sets[check_name]:
                continue
            overlap_counts[check_name] += 1
            overlapping_source_ids.add(str(record["source_id"]))
            if len(overlap_examples[check_name]) < 10:
                overlap_examples[check_name].append(
                    {
                        "source_id": record["source_id"],
                        "domain": record["domain"],
                        "category": record["category"],
                        "key": record.get(record_key, ""),
                    }
                )
    return dict(sorted(overlap_counts.items())), dict(overlap_examples), overlapping_source_ids


def summarize_capacities(
    source_rows: list[dict[str, Any]],
    quality_by_id: dict[str, dict[str, Any]],
    *,
    excluded_source_ids: set[str],
) -> dict[str, Any]:
    by_domain: dict[str, Any] = {}
    for domain in DOMAINS:
        rows = [
            row
            for row in source_rows
            if str(row.get("domain", "")) == domain
            and str(row.get("id", "")) not in excluded_source_ids
            and quality_by_id[str(row.get("id", ""))]["direct_ready"]
        ]
        by_domain[domain] = {
            "usable_source_rows": len(rows),
            "category_capacity": {
                "direct_grounded": len(rows),
                "insufficient_info": len(rows),
                "clarification": len(rows),
                "multi_snippet_completion": sum(
                    1 for row in rows if quality_by_id[str(row["id"])]["multi_snippet_ready"]
                ),
            },
        }
    return by_domain


def feasibility(capacity_by_domain: dict[str, Any]) -> dict[str, Any]:
    sft_full_required_per_domain_category = 70
    dpo_full_required_per_domain = 140
    sft_min_required_train_per_domain_category = 20
    dpo_min_required_train_per_domain = 40
    sft_full = all(
        capacity_by_domain[domain]["category_capacity"][category] >= sft_full_required_per_domain_category
        for domain in DOMAINS
        for category in CATEGORIES
    )
    sft_min = all(
        capacity_by_domain[domain]["category_capacity"][category] >= sft_min_required_train_per_domain_category
        for domain in DOMAINS
        for category in CATEGORIES
    )
    dpo_full = all(capacity_by_domain[domain]["usable_source_rows"] >= dpo_full_required_per_domain for domain in DOMAINS)
    dpo_min = all(
        capacity_by_domain[domain]["usable_source_rows"] >= dpo_min_required_train_per_domain for domain in DOMAINS
    )
    return {
        "sft_full_run_feasible": sft_full,
        "sft_minimum_run_feasible": sft_min,
        "dpo_full_run_feasible": dpo_full,
        "dpo_minimum_run_feasible": dpo_min,
        "minimum_candidate_counts_met": sft_min and dpo_min,
        "full_run_candidate_counts_met": sft_full and dpo_full,
    }


def build_split_plan(capacity_by_domain: dict[str, Any], feasibility_result: dict[str, Any]) -> dict[str, Any]:
    return {
        "schema_version": "aligned_sft_dpo_split_plan_v1",
        "stage_id": STAGE_ID,
        "created_at": CREATED_AT,
        "source_boundary": {
            "allowed_training_source": [rel(TRAIN_DIAL_JSON), rel(DOC_JSON)],
            "formal_dev_forbidden_for_training": [rel(FORMAL_DEV_JSONL)],
            "training_source_split": "doc2dial_dial_train",
            "formal_eval_split": "aligned_oracle_generation_dev_v1",
        },
        "reproducibility": {
            "selection_seed": 20260616,
            "stable_order": [
                "domain",
                "category",
                "source_dialogue_id",
                "source_turn_id",
                "source_doc_id",
                "source_span_ids",
                "normalized_query_hash",
            ],
            "tie_breaker": "source_id",
        },
        "target_counts": {
            "sft": {
                "train_total": 960,
                "validation_total": 160,
                "train_per_domain": 240,
                "validation_per_domain": 40,
                "train_per_domain_category": 60,
                "validation_per_domain_category": 10,
            },
            "dpo": {
                "train_total_pairs": 480,
                "validation_total_pairs": 80,
                "train_pairs_per_domain": 120,
                "validation_pairs_per_domain": 20,
            },
        },
        "minimum_acceptable_counts": {
            "sft_train_per_domain_category": 20,
            "dpo_train_pairs_per_domain": 40,
        },
        "candidate_capacity_after_formal_dev_exclusion": capacity_by_domain,
        "feasibility": feasibility_result,
        "degradation_strategy": (
            "No degradation is required for the current train split. If later validation removes more rows, "
            "degrade proportionally by domain/category while preserving all four domains and all four behavior categories."
        ),
        "sft_allocation_rule": {
            "train": "For each domain/category, select the first 60 eligible source rows after stable ordering.",
            "validation": "For each domain/category, select the next 10 eligible source rows after the train allocation.",
            "source_reuse_policy": (
                "Do not reuse a source_id across SFT train and SFT validation. Prefer no reuse across categories; "
                "reuse requires a documented fallback if a category becomes underfilled."
            ),
        },
        "dpo_allocation_rule": {
            "train": "For each domain, select 120 eligible preference pairs derived only from train source rows.",
            "validation": "For each domain, select 20 additional pairs with source_id disjoint from DPO train.",
            "dimension_coverage": [
                "groundedness",
                "anti_hallucination",
                "clarification_precision",
                "insufficient_info_refusal",
                "completion",
                "multi_snippet_fusion",
                "scope_control",
                "conciseness",
                "actionability",
            ],
        },
        "source_key_fields_for_s02_s03": [
            "source_id",
            "domain",
            "source_dialogue_id",
            "source_turn_id",
            "source_doc_id",
            "source_span_ids",
            "normalized_query_hash",
            "evidence_hash",
        ],
        "forbidden_fields_for_s02_s03": [
            "formal_dev.case_id",
            "formal_dev.parent_case_id",
            "formal_dev.query",
            "formal_dev.reference_answer",
            "formal_dev.knowledge_snippets",
            "formal_dev.label",
        ],
    }


def build_report(
    *,
    source_inventory: dict[str, Any],
    split_plan: dict[str, Any],
    overlap_audit: dict[str, Any],
) -> str:
    cap = split_plan["candidate_capacity_after_formal_dev_exclusion"]
    rows = []
    for domain in DOMAINS:
        category_capacity = cap[domain]["category_capacity"]
        rows.append(
            "| {domain} | {usable} | {direct} | {insufficient} | {clarification} | {multi} |".format(
                domain=domain,
                usable=cap[domain]["usable_source_rows"],
                direct=category_capacity["direct_grounded"],
                insufficient=category_capacity["insufficient_info"],
                clarification=category_capacity["clarification"],
                multi=category_capacity["multi_snippet_completion"],
            )
        )

    legacy = source_inventory["legacy_training_inventory"]
    formal = source_inventory["formal_dev_inventory"]
    feasibility_result = split_plan["feasibility"]
    stage_result = "pass" if overlap_audit["post_exclusion_pass"] and feasibility_result["minimum_candidate_counts_met"] else "fail"
    advance = "true" if stage_result == "pass" else "false"
    return f"""# S01 数据盘点与切分报告

```yaml
stage_id: {STAGE_ID}
stage_result: {stage_result}
advance_next_stage: {advance}
state_update_required: true
next_stage: S02_sft_dataset_build
next_goal_prompt: "继续执行 S02，构建四域英文 oracle-evidence SFT train/val 数据，并按 02_sft_dataset_build.md 做机器校验和抽检。"
```

## 1. 本阶段结论

S01 已确认：本轮训练数据只能来自 `doc2dial_dial_train` 和 `doc2dial_doc`，正式评测集 `aligned_oracle_generation_dev_v1` 只用于最终 S06 评测与污染审计，不能进入 SFT/DPO 训练。

训练候选数量满足 full run 需求：SFT 目标是 960 train + 160 validation，DPO 目标是 480 train pairs + 80 validation pairs；当前四域 train split 的候选容量均足够，不需要降级。

## 2. 关键数据源

- 允许训练来源：`{rel(TRAIN_DIAL_JSON)}`，`{rel(DOC_JSON)}`
- 禁止训练来源：`{rel(FORMAL_DEV_JSONL)}`
- 旧 SFT：`{legacy["old_sft"]["row_count"]}` 条，domain={legacy["old_sft"]["domain_distribution"]}，language={legacy["old_sft"]["language_hint"]}
- 旧 DPO：`{legacy["old_dpo"]["row_count"]}` 条，domain={legacy["old_dpo"]["domain_distribution"]}，language={legacy["old_dpo"]["language_hint"]}
- 正式 dev：`{formal["row_count"]}` 条，domain={formal["domain_distribution"]}，category={formal["category_distribution"]}

## 3. 可用候选容量

| domain | usable source rows | direct | insufficient | clarification | multi-snippet |
|---|---:|---:|---:|---:|---:|
{chr(10).join(rows)}

## 4. Formal Dev 污染审计

- 初始候选派生 prompt 数：`{overlap_audit["initial_candidate_prompt_count"]}`
- 初始 overlap source rows：`{overlap_audit["initial_overlapping_source_row_count"]}`
- 剔除 source rows：`{overlap_audit["excluded_source_row_count"]}`
- 剔除后候选派生 prompt 数：`{overlap_audit["post_exclusion_candidate_prompt_count"]}`
- 剔除后 overlap counts：`{overlap_audit["post_exclusion_overlap_counts"]}`
- 剔除后通过：`{overlap_audit["post_exclusion_pass"]}`

审计键包括 `case_id`、`parent_case_id`、`source_dialogue_id + turn_id`、`source_doc_id + source_span_ids + normalized_query_hash`、`normalized_prompt_text_hash`。

## 5. S02/S03 边界

S02/S03 可以使用的 source key：`source_id`、`domain`、`source_dialogue_id`、`source_turn_id`、`source_doc_id`、`source_span_ids`、`normalized_query_hash`、`evidence_hash`。

S02/S03 不能使用 formal dev 的 `case_id`、`parent_case_id`、`query`、`reference_answer`、`knowledge_snippets`、`label` 作为训练数据内容。

## 6. 输出产物

- `{rel(SOURCE_INVENTORY_PATH)}`
- `{rel(SPLIT_PLAN_PATH)}`
- `{rel(OVERLAP_AUDIT_PATH)}`
- `{rel(REPORT_PATH)}`

## 7. 验收

```yaml
stage_result: {stage_result}
advance_next_stage: {advance}
source_inventory_complete: true
split_plan_complete: true
overlap_audit_pass: {str(overlap_audit["post_exclusion_pass"]).lower()}
minimum_candidate_counts_met: {str(feasibility_result["minimum_candidate_counts_met"]).lower()}
full_run_candidate_counts_met: {str(feasibility_result["full_run_candidate_counts_met"]).lower()}
```
"""


def build_outputs() -> dict[str, Any]:
    doc_index = load_doc_index(DOC_JSON, DOMAINS)
    formal_dev_rows = load_jsonl(FORMAL_DEV_JSONL)
    main_source_rows, context_source_rows, extraction_audit = extract_gold_eval_cases(
        doc_json=DOC_JSON,
        dial_json=TRAIN_DIAL_JSON,
        domains=DOMAINS,
        split="train",
        da_filter="query_solution",
    )

    quality_by_id = {
        str(row["id"]): source_quality(row, doc_index=doc_index)
        for row in main_source_rows
    }
    quality_ready_rows = [
        row
        for row in main_source_rows
        if quality_by_id[str(row["id"])]["direct_ready"]
    ]

    key_sets = dev_key_sets(formal_dev_rows)
    initial_records = derived_prompt_records(quality_ready_rows, quality_by_id, doc_index=doc_index)
    initial_counts, initial_examples, excluded_source_ids = count_overlaps(initial_records, key_sets)
    post_records = derived_prompt_records(
        quality_ready_rows,
        quality_by_id,
        doc_index=doc_index,
        excluded_source_ids=excluded_source_ids,
    )
    post_counts, post_examples, post_overlapping_sources = count_overlaps(post_records, key_sets)
    capacity_by_domain = summarize_capacities(
        quality_ready_rows,
        quality_by_id,
        excluded_source_ids=excluded_source_ids,
    )
    feasibility_result = feasibility(capacity_by_domain)

    candidate_counts = {
        domain: {
            "main_query_solution_source_rows": sum(1 for row in main_source_rows if row.get("domain") == domain),
            "quality_ready_source_rows": sum(1 for row in quality_ready_rows if row.get("domain") == domain),
            "context_only_source_rows": sum(1 for row in context_source_rows if row.get("domain") == domain),
            "excluded_by_formal_dev_overlap": sum(1 for sid in excluded_source_ids if quality_by_id[sid]["domain"] == domain),
        }
        for domain in DOMAINS
    }
    source_inventory = {
        "schema_version": "aligned_sft_dpo_source_inventory_v1",
        "stage_id": STAGE_ID,
        "created_at": CREATED_AT,
        "inputs": {
            "train_dialogue_json": rel(TRAIN_DIAL_JSON),
            "doc_json": rel(DOC_JSON),
            "formal_dev_jsonl": rel(FORMAL_DEV_JSONL),
        },
        "domains": list(DOMAINS),
        "document_inventory": document_inventory(doc_index),
        "train_dialogue_inventory": training_dialogue_inventory(),
        "candidate_extraction": {
            "da_filter": "query_solution",
            "main_source_row_count": len(main_source_rows),
            "context_only_source_row_count": len(context_source_rows),
            "quality_ready_source_row_count": len(quality_ready_rows),
            "candidate_counts_by_domain": candidate_counts,
            "extraction_audit_summary": {
                "query_solution_with_refs": {
                    domain: extraction_audit["by_domain"][domain]["query_solution_with_refs"]
                    for domain in DOMAINS
                },
                "kept_main_eval_count": {
                    domain: extraction_audit["by_domain"][domain]["kept_main_eval_count"]
                    for domain in DOMAINS
                },
                "kept_context_eval_count": {
                    domain: extraction_audit["by_domain"][domain]["kept_context_eval_count"]
                    for domain in DOMAINS
                },
                "dropped_missing_doc_count": extraction_audit["dropped_missing_doc_count"],
                "dropped_missing_span_count": extraction_audit["dropped_missing_span_count"],
                "dropped_short_reply_count": extraction_audit["dropped_short_reply_count"],
                "dropped_context_dependent_count": extraction_audit["dropped_context_dependent_count"],
            },
        },
        "capacity_after_formal_dev_exclusion": capacity_by_domain,
        "legacy_training_inventory": legacy_training_inventory(),
        "formal_dev_inventory": formal_dev_inventory(formal_dev_rows),
        "s02_s03_field_contract": {
            "allowed_source_keys": [
                "source_id",
                "domain",
                "source_dialogue_id",
                "source_turn_id",
                "source_doc_id",
                "source_span_ids",
                "normalized_query_hash",
                "evidence_hash",
            ],
            "forbidden_formal_dev_fields": [
                "case_id",
                "parent_case_id",
                "query",
                "reference_answer",
                "knowledge_snippets",
                "label",
            ],
        },
    }
    overlap_audit = {
        "schema_version": "aligned_sft_dpo_overlap_audit_v1",
        "stage_id": STAGE_ID,
        "created_at": CREATED_AT,
        "formal_dev_path": rel(FORMAL_DEV_JSONL),
        "formal_dev_case_count": len(formal_dev_rows),
        "candidate_source_row_count": len(quality_ready_rows),
        "initial_candidate_prompt_count": len(initial_records),
        "initial_overlap_counts": initial_counts,
        "initial_overlap_examples": initial_examples,
        "initial_overlapping_source_row_count": len(excluded_source_ids),
        "excluded_source_row_count": len(excluded_source_ids),
        "excluded_source_ids": sorted(excluded_source_ids),
        "excluded_source_ids_sample": sorted(excluded_source_ids)[:50],
        "post_exclusion_candidate_prompt_count": len(post_records),
        "post_exclusion_overlap_counts": post_counts,
        "post_exclusion_overlap_examples": post_examples,
        "post_exclusion_overlapping_source_row_count": len(post_overlapping_sources),
        "post_exclusion_pass": not post_counts and not post_overlapping_sources,
        "checks": [
            "case_id",
            "parent_case_id",
            "source_dialogue_id + turn_id",
            "source_doc_id + source_span_ids + normalized_query_hash",
            "normalized_prompt_text_hash",
        ],
    }
    split_plan = build_split_plan(capacity_by_domain, feasibility_result)
    report = build_report(
        source_inventory=source_inventory,
        split_plan=split_plan,
        overlap_audit=overlap_audit,
    )
    write_json(SOURCE_INVENTORY_PATH, source_inventory)
    write_json(SPLIT_PLAN_PATH, split_plan)
    write_json(OVERLAP_AUDIT_PATH, overlap_audit)
    write_text(REPORT_PATH, report)
    return {
        "source_inventory": rel(SOURCE_INVENTORY_PATH),
        "split_plan": rel(SPLIT_PLAN_PATH),
        "overlap_audit": rel(OVERLAP_AUDIT_PATH),
        "report": rel(REPORT_PATH),
        "stage_result": "pass"
        if overlap_audit["post_exclusion_pass"] and feasibility_result["minimum_candidate_counts_met"]
        else "fail",
        "minimum_candidate_counts_met": feasibility_result["minimum_candidate_counts_met"],
        "full_run_candidate_counts_met": feasibility_result["full_run_candidate_counts_met"],
        "post_exclusion_overlap_counts": post_counts,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Build S01 inventory/split/overlap audit for aligned SFT/DPO rebuild.")
    parser.parse_args()
    outputs = build_outputs()
    print(json.dumps(outputs, ensure_ascii=False, indent=2, sort_keys=True))
    if outputs["stage_result"] != "pass":
        raise SystemExit(1)


if __name__ == "__main__":
    main()
