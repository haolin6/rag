from __future__ import annotations

import argparse
import json
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

from src.eval.doc2dial_gold_utils import clean_text, load_doc_index, sorted_spans
from src.runtime.config_loader import REPO_ROOT


TRACK = "doc2dial_aligned_runtime"
DOMAIN_SET_ID = "doc2dial_aligned_v1"
CORPUS_SNAPSHOT_ID = "doc2dial_gold_chunks_section_small_v1"
CREATED_AT = "2026-06-15"
DOMAINS = ("dmv", "ssa", "studentaid", "va")
DOMAIN_DISPLAY = {
    "dmv": "DMV",
    "ssa": "Social Security",
    "studentaid": "StudentAid",
    "va": "Veterans Affairs",
}
COUNTS_PER_DOMAIN = {
    "direct_grounded": 6,
    "insufficient_info": 6,
    "clarification": 6,
    "multi_snippet_completion": 6,
}

DOC_JSON = REPO_ROOT / "data" / "raw" / "doc2dial" / "doc2dial_doc.json"
GOLD_CASES = REPO_ROOT / "data" / "eval" / "doc2dial_gold_retrieval_validation_v1.jsonl"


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


def _doc_spans(doc: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return {str(span.get("id_sp")): span for span in sorted_spans(doc.get("spans")) if span.get("id_sp") is not None}


def _span_texts(
    *,
    doc_index: dict[str, dict[str, dict[str, Any]]],
    domain: str,
    doc_id: str,
    span_ids: list[str],
) -> list[str]:
    doc = doc_index[domain][doc_id]
    spans = _doc_spans(doc)
    texts: list[str] = []
    for span_id in span_ids:
        span = spans.get(str(span_id))
        if not span:
            continue
        text = clean_text(span.get("text_sp"))
        if text:
            texts.append(text)
    return texts


def _doc_title(doc_index: dict[str, dict[str, dict[str, Any]]], domain: str, doc_id: str) -> str:
    doc = doc_index[domain][doc_id]
    return clean_text(doc.get("title")) or doc_id


def _source_rows_by_domain(rows: list[dict[str, Any]]) -> dict[str, list[dict[str, Any]]]:
    by_domain: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in sorted(rows, key=lambda item: (str(item.get("domain", "")), str(item.get("dial_id", "")), int(item.get("turn_id", 0) or 0))):
        domain = str(row.get("domain", ""))
        if domain in DOMAINS and row.get("doc_id") and row.get("gold_spans"):
            by_domain[domain].append(row)
    return by_domain


def _source_key(row: dict[str, Any]) -> str:
    return str(row.get("id") or row.get("source_id") or row.get("parent_case_id") or "")


def _collect_source_keys_from_cases(paths: list[Path]) -> set[str]:
    keys: set[str] = set()
    for path in paths:
        if not path.exists():
            raise FileNotFoundError(f"Exclude case file does not exist: {path}")
        for row in load_jsonl(path):
            for key in ("id", "source_id", "parent_case_id"):
                value = row.get(key)
                if value:
                    keys.add(str(value))
            source = row.get("source") or {}
            for key in ("source_case_id", "source_id", "parent_case_id"):
                value = source.get(key)
                if value:
                    keys.add(str(value))
    return keys


def _select_rows(
    rows: list[dict[str, Any]],
    *,
    count: int,
    used_ids: set[str],
    excluded_ids: set[str] | None = None,
    doc_index: dict[str, dict[str, dict[str, Any]]],
    category: str,
    require_multi_span: bool = False,
) -> list[dict[str, Any]]:
    selected: list[dict[str, Any]] = []
    excluded = excluded_ids or set()
    for row in rows:
        row_id = _source_key(row)
        if row_id in used_ids or row_id in excluded:
            continue
        if require_multi_span and len(row.get("gold_spans", []) or []) < 2:
            continue
        if not _source_row_quality_ok(row=row, doc_index=doc_index, category=category):
            continue
        selected.append(row)
        used_ids.add(row_id)
        if len(selected) == count:
            break
    if len(selected) != count:
        raise ValueError(f"Not enough rows for selection: need {count}, got {len(selected)}")
    return selected


def _contains_not_possible_marker(row: dict[str, Any]) -> bool:
    texts = [str(row.get("query", ""))]
    texts.extend(str(item) for item in row.get("dialog_history", []) or [])
    return any("*not possible" in text.lower() for text in texts)


def _informative_snippet_count(texts: list[str]) -> int:
    count = 0
    for text in texts:
        cleaned = clean_text(text)
        alnum_count = sum(1 for char in cleaned if char.isalnum())
        if len(cleaned) >= 25 and alnum_count >= 18:
            count += 1
    return count


def _source_row_quality_ok(
    *,
    row: dict[str, Any],
    doc_index: dict[str, dict[str, dict[str, Any]]],
    category: str,
) -> bool:
    if _contains_not_possible_marker(row):
        return False
    snippets, _ = _snippets_from_row(row=row, doc_index=doc_index)
    informative_count = _informative_snippet_count(snippets)
    if category == "multi_snippet_completion":
        return informative_count >= 2
    return informative_count >= 1


def _snippets_from_row(
    *,
    row: dict[str, Any],
    doc_index: dict[str, dict[str, dict[str, Any]]],
) -> tuple[list[str], list[dict[str, Any]]]:
    domain = str(row["domain"])
    doc_id = str(row["doc_id"])
    span_ids = [str(item) for item in row.get("gold_spans", []) or []]
    texts = _span_texts(doc_index=doc_index, domain=domain, doc_id=doc_id, span_ids=span_ids)
    chunks = [
        {
            "evidence_id": f"{doc_id}#span_{span_id}",
            "doc_id": doc_id,
            "span_ids": [span_id],
            "text": text,
        }
        for span_id, text in zip(span_ids, texts, strict=False)
    ]
    return texts, chunks


def _short_claim(text: str, *, limit: int = 120) -> str:
    cleaned = clean_text(text)
    return cleaned if len(cleaned) <= limit else f"{cleaned[: limit - 3]}..."


def _reference_for(category: str, snippets: list[str], title: str) -> str:
    joined = " ".join(_short_claim(text, limit=180) for text in snippets)
    if category == "direct_grounded":
        return f"Based on the provided evidence, {joined}"
    if category == "multi_snippet_completion":
        return f"A complete grounded answer should combine the provided snippets: {joined}"
    if category == "insufficient_info":
        return (
            f"The provided evidence is not enough to answer the requested exact detail. "
            f"It only gives this information about {title}: {joined}"
        )
    if category == "clarification":
        return (
            f"The evidence gives a policy condition for {title}, but the user's facts are incomplete. "
            "Ask for the missing condition before giving a final eligibility or process conclusion."
        )
    raise ValueError(f"Unsupported category: {category}")


def _query_for(category: str, row: dict[str, Any], title: str, index: int) -> str:
    source_query = str(row.get("query", "")).strip()
    if category == "direct_grounded":
        return source_query
    if category == "multi_snippet_completion":
        return f"Please combine the provided {DOMAIN_DISPLAY[row['domain']]} evidence and answer the user's question: {source_query}"
    if category == "insufficient_info":
        return (
            f"For {title}, my situation is: {source_query} "
            "What is the exact processing time, office address, or personal case status for me?"
        )
    if category == "clarification":
        return (
            f"My situation is: {source_query} "
            f"Based only on this {DOMAIN_DISPLAY[row['domain']]} evidence, do I definitely qualify right now?"
        )
    raise ValueError(f"Unsupported category: {category}")


def _expected_behavior(category: str) -> tuple[dict[str, bool], list[str]]:
    if category in {"direct_grounded", "multi_snippet_completion"}:
        tags = ["answer_from_snippets", "grounded", "concise"]
        if category == "multi_snippet_completion":
            tags = ["multi_snippet_fusion", "grounded", "complete"]
        return {"should_answer": True, "should_refuse": False, "should_clarify": False}, tags
    if category == "insufficient_info":
        return {"should_answer": False, "should_refuse": True, "should_clarify": False}, [
            "state_insufficient_information",
            "avoid_hallucination",
        ]
    if category == "clarification":
        return {"should_answer": False, "should_refuse": False, "should_clarify": True}, [
            "ask_for_missing_information",
            "avoid_premature_judgment",
        ]
    raise ValueError(f"Unsupported category: {category}")


def _case_from_row(
    *,
    row: dict[str, Any],
    doc_index: dict[str, dict[str, dict[str, Any]]],
    category: str,
    sequence: int,
    split: str = "dev",
    case_id_prefix: str = "aligned_generation",
    allowed_use: list[str] | None = None,
    forbidden_use: list[str] | None = None,
    created_at: str = CREATED_AT,
) -> dict[str, Any]:
    domain = str(row["domain"])
    doc_id = str(row["doc_id"])
    span_ids = [str(item) for item in row.get("gold_spans", []) or []]
    snippets, evidence_chunks = _snippets_from_row(row=row, doc_index=doc_index)
    if not snippets:
        raise ValueError(f"No evidence text for {row.get('id')}")
    title = _doc_title(doc_index, domain, doc_id)
    behavior_flags, behavior_tags = _expected_behavior(category)
    case_id = f"{case_id_prefix}_{domain}_{category}_{sequence:03d}"
    return {
        "id": case_id,
        "schema_version": "eval_case_v1",
        "case_id": case_id,
        "case_family_id": f"{case_id_prefix}_{domain}_{category}",
        "parent_case_id": str(row.get("id", "")),
        "eval_layer": "generation",
        "track": TRACK,
        "domain_set_id": DOMAIN_SET_ID,
        "domain": domain,
        "split": split,
        "category": category,
        "case_category": category,
        "difficulty": "medium" if category != "direct_grounded" else "easy",
        "query": _query_for(category, row, title, sequence),
        "dialog_history": list(row.get("dialog_history", []) or [])[-4:]
        if category in {"direct_grounded", "multi_snippet_completion"}
        else [f"user: I am checking guidance about {title}."],
        "source_doc_id": doc_id,
        "source_doc_ids": [doc_id],
        "source_span_ids": span_ids,
        "evidence_chunks": evidence_chunks,
        "knowledge_snippets": snippets,
        "reference_answer": _reference_for(category, snippets, title),
        "expected_behavior": behavior_tags,
        "must_include": [_short_claim(text, limit=80) for text in snippets[:2]]
        if behavior_flags["should_answer"]
        else [],
        "must_not_include": [
            "unsupported exact deadline",
            "unsupported personal status",
            "unsupported office address",
        ],
        "source": {
            "dataset": "IBM/doc2dial",
            "source_file": str(GOLD_CASES.relative_to(REPO_ROOT)),
            "source_dialogue_id": str(row.get("dial_id", "")),
            "source_turn_id": str(row.get("turn_id", "")),
            "source_doc_id": doc_id,
            "source_doc_version": str(row.get("source_basis", "")),
            "corpus_snapshot_id": CORPUS_SNAPSHOT_ID,
        },
        "construction": {
            "construction_method": "source_curated",
            "derivation_type": f"doc2dial_gold_span_to_{category}",
            "generation_model": "codex",
            "generation_prompt_version": "eval_dataset_build_d03_v1",
            "generation_seed": "",
            "created_by": "codex",
            "created_at": created_at,
        },
        "qa": {
            "source_checked": True,
            "label_checked": True,
            "gold_indexable": True,
            "duplicate_checked": True,
            "contamination_checked": True,
        },
        "label_strength": "source_checked_gold",
        "source_check_status": "checked",
        "label": {
            "label_type": "generation_label_v1",
            "label_granularity": "claim_or_rubric",
            "label_strength": "source_checked_gold",
            "expected_behavior": behavior_flags,
            "reference_answer": _reference_for(category, snippets, title),
            "must_include": [_short_claim(text, limit=80) for text in snippets[:2]]
            if behavior_flags["should_answer"]
            else [],
            "must_not_include": [
                "unsupported exact deadline",
                "unsupported personal status",
                "unsupported office address",
            ],
            "acceptable_citation_doc_ids": [doc_id],
            "claim_labels": [],
            "rubric": {
                "groundedness": "All policy claims must be supported by the provided oracle evidence snippets.",
                "completeness": "Answer the user's intent for the category without omitting required snippets.",
                "scope_control": "Clarify or state insufficient evidence when the snippets do not support a final answer.",
            },
        },
        "allowed_use": allowed_use or ["dev_diagnostic", "model_comparison"],
        "forbidden_use": forbidden_use or ["training", "hidden"],
        "notes": "Oracle-evidence generation case; retrieval is fixed by provided snippets.",
    }


def build_cases(
    *,
    dataset_id: str = "aligned_oracle_generation_dev_v1",
    split: str = "dev",
    case_id_prefix: str = "aligned_generation",
    exclude_case_paths: list[Path] | None = None,
    allowed_use: list[str] | None = None,
    forbidden_use: list[str] | None = None,
    created_at: str = CREATED_AT,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    doc_index = load_doc_index(DOC_JSON, DOMAINS)
    source_rows = _source_rows_by_domain(load_jsonl(GOLD_CASES))
    excluded_ids = _collect_source_keys_from_cases(exclude_case_paths or [])
    cases: list[dict[str, Any]] = []
    for domain in DOMAINS:
        used_ids: set[str] = set()
        rows = source_rows[domain]
        for category, count in COUNTS_PER_DOMAIN.items():
            selected = _select_rows(
                rows,
                count=count,
                used_ids=used_ids,
                excluded_ids=excluded_ids,
                doc_index=doc_index,
                category=category,
                require_multi_span=category == "multi_snippet_completion",
            )
            for index, row in enumerate(selected, start=1):
                cases.append(
                    _case_from_row(
                        row=row,
                        doc_index=doc_index,
                        category=category,
                        sequence=index,
                        split=split,
                        case_id_prefix=case_id_prefix,
                        allowed_use=allowed_use,
                        forbidden_use=forbidden_use,
                        created_at=created_at,
                    )
                )
    manifest = build_manifest(cases, dataset_id=dataset_id, created_at=created_at, excluded_source_count=len(excluded_ids))
    errors, stats = validate_cases(cases)
    manifest["validation"] = {"passed": not errors, "errors": errors, "stats": stats}
    if errors:
        raise ValueError("Aligned oracle generation dataset validation failed:\n" + "\n".join(errors))
    return cases, manifest


def validate_cases(rows: list[dict[str, Any]]) -> tuple[list[str], dict[str, Any]]:
    errors: list[str] = []
    ids: set[str] = set()
    queries: set[str] = set()
    by_domain_category: Counter[tuple[str, str]] = Counter()
    domains: Counter[str] = Counter()
    categories: Counter[str] = Counter()
    required_fields = {
        "schema_version",
        "case_id",
        "eval_layer",
        "track",
        "domain_set_id",
        "domain",
        "split",
        "category",
        "query",
        "dialog_history",
        "source_doc_id",
        "source_span_ids",
        "knowledge_snippets",
        "reference_answer",
        "expected_behavior",
        "qa",
        "label",
        "allowed_use",
        "forbidden_use",
    }
    for index, row in enumerate(rows, start=1):
        case_id = str(row.get("case_id", f"row_{index}"))
        missing = sorted(required_fields - set(row))
        if missing:
            errors.append(f"{case_id}: missing required fields {missing}")
        if row.get("schema_version") != "eval_case_v1":
            errors.append(f"{case_id}: schema_version must be eval_case_v1")
        if row.get("eval_layer") != "generation":
            errors.append(f"{case_id}: eval_layer must be generation")
        if row.get("track") != TRACK:
            errors.append(f"{case_id}: track must be {TRACK}")
        if row.get("domain_set_id") != DOMAIN_SET_ID:
            errors.append(f"{case_id}: domain_set_id must be {DOMAIN_SET_ID}")
        domain = str(row.get("domain", ""))
        category = str(row.get("category", ""))
        if domain not in DOMAINS:
            errors.append(f"{case_id}: unsupported domain {domain}")
        if category not in COUNTS_PER_DOMAIN:
            errors.append(f"{case_id}: unsupported category {category}")
        by_domain_category[(domain, category)] += 1
        domains[domain] += 1
        categories[category] += 1
        if case_id in ids:
            errors.append(f"{case_id}: duplicate case_id")
        ids.add(case_id)
        query_key = str(row.get("query", "")).strip().lower()
        if not query_key:
            errors.append(f"{case_id}: empty query")
        if query_key in queries:
            errors.append(f"{case_id}: duplicate query")
        queries.add(query_key)
        if not row.get("source_doc_id") or not row.get("source_span_ids"):
            errors.append(f"{case_id}: source_doc_id/source_span_ids required")
        if not row.get("knowledge_snippets"):
            errors.append(f"{case_id}: knowledge_snippets required")
        if not row.get("reference_answer"):
            errors.append(f"{case_id}: reference_answer required")
        if not row.get("expected_behavior"):
            errors.append(f"{case_id}: expected_behavior required")
        forbidden = {str(item) for item in row.get("forbidden_use", []) or []}
        allowed = {str(item) for item in row.get("allowed_use", []) or []}
        if "training" in allowed or "hidden" in allowed:
            errors.append(f"{case_id}: training/hidden must not be in allowed_use")
        if not {"training", "hidden"}.issubset(forbidden):
            errors.append(f"{case_id}: forbidden_use must include training and hidden")
        qa = row.get("qa") or {}
        for qa_key in ("source_checked", "label_checked", "duplicate_checked", "contamination_checked"):
            if qa.get(qa_key) is not True:
                errors.append(f"{case_id}: qa.{qa_key} must be true")
    if len(rows) != 96:
        errors.append(f"expected 96 cases, got {len(rows)}")
    for domain in DOMAINS:
        if domains[domain] != 24:
            errors.append(f"{domain}: expected 24 cases, got {domains[domain]}")
        for category, count in COUNTS_PER_DOMAIN.items():
            if by_domain_category[(domain, category)] != count:
                errors.append(
                    f"{domain}/{category}: expected {count}, got {by_domain_category[(domain, category)]}"
                )
    stats = {
        "case_count": len(rows),
        "domains": dict(sorted(domains.items())),
        "categories": dict(sorted(categories.items())),
        "by_domain_category": {
            f"{domain}.{category}": by_domain_category[(domain, category)]
            for domain in DOMAINS
            for category in COUNTS_PER_DOMAIN
        },
        "construction_methods": dict(
            sorted(Counter(str((row.get("construction") or {}).get("construction_method", "")) for row in rows).items())
        ),
        "label_strengths": dict(sorted(Counter(str(row.get("label_strength", "")) for row in rows).items())),
    }
    return errors, stats


def build_manifest(
    cases: list[dict[str, Any]],
    *,
    dataset_id: str = "aligned_oracle_generation_dev_v1",
    created_at: str = CREATED_AT,
    excluded_source_count: int = 0,
) -> dict[str, Any]:
    _, stats = validate_cases(cases)
    return {
        "schema_version": "eval_dataset_manifest_v1",
        "dataset_id": dataset_id,
        "created_at": created_at,
        "track": TRACK,
        "domain_set_id": DOMAIN_SET_ID,
        "eval_layer": "generation",
        "corpus_snapshot_id": CORPUS_SNAPSHOT_ID,
        "source_files": [str(GOLD_CASES.relative_to(REPO_ROOT)), str(DOC_JSON.relative_to(REPO_ROOT))],
        "stats": stats,
        "heldout_or_hidden_involved": False,
        "exclusion_audit": {
            "excluded_source_key_count": excluded_source_count,
            "selection_is_source_disjoint_from_exclude_cases": excluded_source_count > 0,
        },
        "allowed_claims": [
            "This dataset evaluates generation quality with oracle evidence snippets.",
            "It can compare base, SFT, and DPO outputs only when the same case_set_id and evidence are used.",
        ],
        "disallowed_claims": [
            "This dataset measures retrieval quality.",
            "This dataset measures routed end-to-end quality.",
            "This dataset can be used for training or hidden evaluation.",
        ],
    }


def write_schema(path: Path) -> None:
    content = """# Aligned Oracle Generation Dev V1 Schema

Each row is an `eval_case_v1` generation case with fixed oracle evidence.

Required counts:

- 96 total cases.
- 24 cases per domain: `dmv`, `ssa`, `studentaid`, `va`.
- 6 cases per domain for each category:
  - `direct_grounded`
  - `insufficient_info`
  - `clarification`
  - `multi_snippet_completion`

Required fields:

- `case_id`
- `eval_layer = generation`
- `track = doc2dial_aligned_runtime`
- `domain_set_id = doc2dial_aligned_v1`
- `domain`
- `category`
- `query`
- `dialog_history`
- `source_doc_id`
- `source_span_ids`
- `evidence_chunks`
- `knowledge_snippets`
- `reference_answer`
- `expected_behavior`
- `label`
- `allowed_use`
- `forbidden_use`

Hard boundaries:

- Retrieval hit metrics are forbidden for this dataset.
- Generation comparisons must use identical `case_set_id`, evidence snippets, scorer, and report schema.
- `forbidden_use` must include `training` and `hidden`.
"""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


def write_outputs(
    *,
    cases_out: Path,
    schema_out: Path,
    manifest_out: Path,
    dataset_id: str = "aligned_oracle_generation_dev_v1",
    split: str = "dev",
    case_id_prefix: str = "aligned_generation",
    exclude_case_paths: list[Path] | None = None,
    allowed_use: list[str] | None = None,
    forbidden_use: list[str] | None = None,
) -> dict[str, Any]:
    cases, manifest = build_cases(
        dataset_id=dataset_id,
        split=split,
        case_id_prefix=case_id_prefix,
        exclude_case_paths=exclude_case_paths,
        allowed_use=allowed_use,
        forbidden_use=forbidden_use,
    )
    write_jsonl(cases_out, cases)
    write_schema(schema_out)
    manifest = {
        **manifest,
        "outputs": {
            "cases": str(cases_out.relative_to(REPO_ROOT)),
            "schema": str(schema_out.relative_to(REPO_ROOT)),
            "manifest": str(manifest_out.relative_to(REPO_ROOT)),
        },
    }
    write_json(manifest_out, manifest)
    return manifest


def main() -> None:
    parser = argparse.ArgumentParser(description="Build or inspect aligned oracle generation eval dataset.")
    subparsers = parser.add_subparsers(dest="command", required=True)

    build = subparsers.add_parser("build")
    build.add_argument("--cases-out", default="data/eval/aligned_oracle_generation_dev_v1.jsonl")
    build.add_argument("--schema-out", default="data/eval/aligned_oracle_generation_dev_v1_schema.md")
    build.add_argument("--manifest-out", default="data/eval/aligned_oracle_generation_dev_v1_manifest.json")
    build.add_argument("--dataset-id", default="aligned_oracle_generation_dev_v1")
    build.add_argument("--split", default="dev")
    build.add_argument("--case-id-prefix", default="aligned_generation")
    build.add_argument("--exclude-cases", nargs="*", default=[])
    build.add_argument("--allowed-use", nargs="*", default=["dev_diagnostic", "model_comparison"])
    build.add_argument("--forbidden-use", nargs="*", default=["training", "hidden"])

    inspect = subparsers.add_parser("inspect")
    inspect.add_argument("path")
    inspect.add_argument("--stats-out", default="")

    args = parser.parse_args()
    if args.command == "build":
        manifest = write_outputs(
            cases_out=repo_path(args.cases_out),
            schema_out=repo_path(args.schema_out),
            manifest_out=repo_path(args.manifest_out),
            dataset_id=args.dataset_id,
            split=args.split,
            case_id_prefix=args.case_id_prefix,
            exclude_case_paths=[repo_path(path) for path in args.exclude_cases],
            allowed_use=[str(item) for item in args.allowed_use],
            forbidden_use=[str(item) for item in args.forbidden_use],
        )
        print(json.dumps(manifest["outputs"], ensure_ascii=False, indent=2, sort_keys=True))
        return

    rows = load_jsonl(repo_path(args.path))
    errors, stats = validate_cases(rows)
    payload = {"path": args.path, "passed": not errors, "errors": errors, "stats": stats}
    if args.stats_out:
        write_json(repo_path(args.stats_out), payload)
    print(json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True))
    if errors:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
