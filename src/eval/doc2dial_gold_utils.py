from __future__ import annotations

import csv
import json
import math
import re
import time
from collections import Counter, defaultdict
from dataclasses import replace
from pathlib import Path
from typing import Any, Iterable

from src.rag.chunking import estimate_token_count
from src.rag.embeddings import build_embedder
from src.rag.reranker import build_reranker
from src.rag.retriever import DomainRetriever
from src.runtime.config_loader import REPO_ROOT
from src.runtime.types import DomainSpec, RetrievalHit


DOC2DIAL_DOMAINS = ("dmv", "ssa", "studentaid", "va")
SHORT_REPLY_VALUES = {
    "a",
    "ok",
    "okay",
    "yes",
    "no",
    "yeah",
    "yep",
    "nope",
    "sure",
    "thanks",
    "thank you",
}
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
}


def repo_path(path: str | Path) -> Path:
    candidate = Path(path)
    return candidate if candidate.is_absolute() else REPO_ROOT / candidate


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


def write_jsonl(path: Path, rows: Iterable[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as handle:
        for row in rows:
            handle.write(json.dumps(row, ensure_ascii=False) + "\n")


def write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")


def write_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fieldnames = sorted({key for row in rows for key in row})
    preferred = [
        "variant",
        "case_count",
        "gold_span_chunk_coverage",
        "span_hit_at_1",
        "span_hit_at_5",
        "span_hit_at_10",
        "span_hit_at_20",
        "span_mrr",
        "doc_hit_at_1",
        "doc_hit_at_20",
        "wrong_doc_top1_rate",
        "empty_result_rate",
        "avg_latency_ms",
        "p95_latency_ms",
        "avg_chunk_tokens",
        "p95_chunk_tokens",
        "too_short_chunk_rate",
        "gold_span_dropped_count",
        "rerank_changed_top1_rate",
        "rerank_promoted_gold_count",
        "rerank_demoted_gold_count",
    ]
    ordered = [key for key in preferred if key in fieldnames]
    ordered.extend(key for key in fieldnames if key not in set(ordered))
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=ordered)
        writer.writeheader()
        for row in rows:
            writer.writerow(row)


def parse_domains(values: list[str] | tuple[str, ...] | str) -> tuple[str, ...]:
    if isinstance(values, str):
        raw = [values]
    else:
        raw = list(values)
    if not raw or any(item.lower() == "all" for item in raw):
        return DOC2DIAL_DOMAINS
    domains = tuple(dict.fromkeys(item.strip().lower() for item in raw if item.strip()))
    unknown = sorted(set(domains) - set(DOC2DIAL_DOMAINS))
    if unknown:
        raise ValueError(f"Unsupported Doc2Dial domains: {unknown}")
    return domains


def slugify(value: str) -> str:
    cleaned = re.sub(r"[^0-9A-Za-z\u4e00-\u9fff]+", "-", value.strip().lower())
    return cleaned.strip("-") or "document"


def clean_text(value: object) -> str:
    return re.sub(r"\s+", " ", str(value or "").strip())


def sorted_spans(spans: object) -> list[dict[str, Any]]:
    if isinstance(spans, dict):
        rows = [row for row in spans.values() if isinstance(row, dict)]
    elif isinstance(spans, list):
        rows = [row for row in spans if isinstance(row, dict)]
    else:
        rows = []

    def key(row: dict[str, Any]) -> tuple[int, int, str]:
        span_id = str(row.get("id_sp", ""))
        numeric_tail = re.findall(r"\d+", span_id)
        return (
            int(row.get("start_sp", 0) or 0),
            int(numeric_tail[-1]) if numeric_tail else 0,
            span_id,
        )

    return sorted(rows, key=key)


def is_heading_span(span: dict[str, Any]) -> bool:
    return str(span.get("tag", "")).lower().startswith("h")


def load_doc_index(doc_json: Path, domains: tuple[str, ...]) -> dict[str, dict[str, dict[str, Any]]]:
    payload = load_json(doc_json)
    doc_data = payload.get("doc_data", {})
    index: dict[str, dict[str, dict[str, Any]]] = {}
    for domain in domains:
        domain_docs = doc_data.get(domain, {})
        if not isinstance(domain_docs, dict):
            raise ValueError(f"Missing Doc2Dial document domain: {domain}")
        index[domain] = {
            str(doc_id): doc
            for doc_id, doc in domain_docs.items()
            if isinstance(doc, dict)
        }
    return index


def span_id_set(doc: dict[str, Any]) -> set[str]:
    return {
        str(span.get("id_sp"))
        for span in sorted_spans(doc.get("spans"))
        if span.get("id_sp") is not None
    }


def turn_references(turn: dict[str, Any]) -> list[dict[str, str]]:
    refs = turn.get("references", [])
    if not isinstance(refs, list):
        return []
    normalized: list[dict[str, str]] = []
    for ref in refs:
        if not isinstance(ref, dict) or ref.get("sp_id") is None:
            continue
        normalized.append(
            {
                "sp_id": str(ref.get("sp_id")),
                "label": str(ref.get("label") or ""),
            }
        )
    return normalized


def _query_tokens(query: str) -> list[str]:
    return re.findall(r"[A-Za-z0-9]+(?:[-'][A-Za-z0-9]+)?|[\u4e00-\u9fff]", query.lower())


def is_short_reply(query: str) -> bool:
    normalized = clean_text(query).lower().strip(" .?!,;:\"'")
    if normalized in SHORT_REPLY_VALUES:
        return True
    tokens = _query_tokens(normalized)
    return len(tokens) <= 1


def is_context_dependent(query: str) -> bool:
    tokens = _query_tokens(query)
    if not tokens:
        return True
    if is_short_reply(query):
        return True
    token_set = set(tokens)
    if len(tokens) <= 5 and token_set & CONTEXT_MARKERS:
        return True
    lowered = clean_text(query).lower()
    return bool(re.search(r"\b(what about|how about|and if|does that|do that)\b", lowered))


def build_history(turns: list[dict[str, Any]], turn_index: int) -> list[str]:
    history: list[str] = []
    for previous in turns[:turn_index]:
        role = str(previous.get("role") or "").strip() or "unknown"
        utterance = clean_text(previous.get("utterance"))
        if utterance:
            history.append(f"{role}: {utterance}")
    return history


def make_case_id(split: str, domain: str, dial_id: str, turn_id: object) -> str:
    return f"doc2dial_{split}_{domain}_{slugify(str(dial_id))}_turn_{turn_id}"


def extract_gold_eval_cases(
    *,
    doc_json: Path,
    dial_json: Path,
    domains: tuple[str, ...],
    split: str,
    da_filter: str,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], dict[str, Any]]:
    doc_index = load_doc_index(doc_json, domains)
    payload = load_json(dial_json)
    dial_data = payload.get("dial_data", {})
    main_cases: list[dict[str, Any]] = []
    context_cases: list[dict[str, Any]] = []
    dropped_cases: list[dict[str, Any]] = []
    audit: dict[str, Any] = {
        "source_dial_json": str(dial_json),
        "source_doc_json": str(doc_json),
        "domains": list(domains),
        "total_user_turns_with_refs": 0,
        "query_solution_with_refs": 0,
        "kept_main_eval_count": 0,
        "kept_context_eval_count": 0,
        "dropped_short_reply_count": 0,
        "dropped_context_dependent_count": 0,
        "dropped_da_filter_count": 0,
        "dropped_missing_doc_count": 0,
        "dropped_missing_span_count": 0,
        "by_domain": {},
        "dropped_reason_counts": {},
        "dropped_cases": dropped_cases,
    }

    reason_counts: Counter[str] = Counter()

    def record_drop(
        *,
        reason: str,
        domain: str,
        doc_id: str,
        dial_id: str,
        turn: dict[str, Any],
        gold_spans: list[str],
    ) -> None:
        reason_counts[reason] += 1
        dropped_cases.append(
            {
                "id": make_case_id(split, domain, dial_id, turn.get("turn_id", "")),
                "domain": domain,
                "doc_id": doc_id,
                "dial_id": dial_id,
                "turn_id": turn.get("turn_id", ""),
                "da": turn.get("da", ""),
                "gold_spans": gold_spans,
                "reason": reason,
            }
        )

    for domain in domains:
        domain_stats = {
            "total_user_turns_with_refs": 0,
            "query_solution_with_refs": 0,
            "kept_main_eval_count": 0,
            "kept_context_eval_count": 0,
            "dropped_short_reply_count": 0,
            "dropped_context_dependent_count": 0,
            "dropped_da_filter_count": 0,
            "dropped_missing_doc_count": 0,
            "dropped_missing_span_count": 0,
        }
        domain_dialogues = dial_data.get(domain, {})
        if not isinstance(domain_dialogues, dict):
            continue
        for doc_id, dialogues in domain_dialogues.items():
            if not isinstance(dialogues, list):
                continue
            doc = doc_index.get(domain, {}).get(str(doc_id))
            valid_spans = span_id_set(doc) if doc else set()
            for dialogue in dialogues:
                if not isinstance(dialogue, dict):
                    continue
                dial_id = str(dialogue.get("dial_id") or "")
                turns = [turn for turn in dialogue.get("turns", []) if isinstance(turn, dict)]
                for turn_index, turn in enumerate(turns):
                    if str(turn.get("role")) != "user":
                        continue
                    refs = turn_references(turn)
                    if not refs:
                        continue
                    audit["total_user_turns_with_refs"] += 1
                    domain_stats["total_user_turns_with_refs"] += 1
                    gold_spans = list(dict.fromkeys(ref["sp_id"] for ref in refs))
                    if str(turn.get("da")) == da_filter:
                        audit["query_solution_with_refs"] += 1
                        domain_stats["query_solution_with_refs"] += 1
                    else:
                        audit["dropped_da_filter_count"] += 1
                        domain_stats["dropped_da_filter_count"] += 1
                        record_drop(
                            reason="da_filter_mismatch",
                            domain=domain,
                            doc_id=str(doc_id),
                            dial_id=dial_id,
                            turn=turn,
                            gold_spans=gold_spans,
                        )
                        continue

                    if doc is None:
                        audit["dropped_missing_doc_count"] += 1
                        domain_stats["dropped_missing_doc_count"] += 1
                        record_drop(
                            reason="missing_doc",
                            domain=domain,
                            doc_id=str(doc_id),
                            dial_id=dial_id,
                            turn=turn,
                            gold_spans=gold_spans,
                        )
                        continue

                    missing_spans = sorted(set(gold_spans) - valid_spans)
                    if missing_spans:
                        audit["dropped_missing_span_count"] += 1
                        domain_stats["dropped_missing_span_count"] += 1
                        record_drop(
                            reason=f"missing_span:{','.join(missing_spans)}",
                            domain=domain,
                            doc_id=str(doc_id),
                            dial_id=dial_id,
                            turn=turn,
                            gold_spans=gold_spans,
                        )
                        continue

                    query = clean_text(turn.get("utterance"))
                    history = build_history(turns, turn_index)
                    context_dependent = is_context_dependent(query)
                    short_reply = is_short_reply(query)
                    case = {
                        "id": make_case_id(split, domain, dial_id, turn.get("turn_id", "")),
                        "eval_type": "doc2dial_gold_retrieval",
                        "split": split,
                        "domain": domain,
                        "doc_id": str(doc_id),
                        "dial_id": dial_id,
                        "turn_id": int(turn.get("turn_id", 0) or 0),
                        "da": str(turn.get("da") or ""),
                        "query": query,
                        "dialog_history": history,
                        "has_dialog_history": bool(history),
                        "gold_spans": gold_spans,
                        "gold_span_labels": list(dict.fromkeys(ref["label"] for ref in refs if ref["label"])),
                        "gold_source": "doc2dial.references.sp_id",
                        "source_basis": f"doc2dial_{split}",
                        "label_method": "dataset_gold_span",
                        "case_category": "answerable",
                        "is_context_dependent": context_dependent,
                        "notes": "",
                    }
                    if short_reply or context_dependent:
                        if short_reply:
                            audit["dropped_short_reply_count"] += 1
                            domain_stats["dropped_short_reply_count"] += 1
                            reason = "short_reply_context_only"
                        else:
                            audit["dropped_context_dependent_count"] += 1
                            domain_stats["dropped_context_dependent_count"] += 1
                            reason = "context_dependent_context_only"
                        record_drop(
                            reason=reason,
                            domain=domain,
                            doc_id=str(doc_id),
                            dial_id=dial_id,
                            turn=turn,
                            gold_spans=gold_spans,
                        )
                        context_cases.append({**case, "case_category": "answerable_context"})
                        domain_stats["kept_context_eval_count"] += 1
                        continue

                    main_cases.append(case)
                    domain_stats["kept_main_eval_count"] += 1

        audit["by_domain"][domain] = domain_stats

    audit["kept_main_eval_count"] = len(main_cases)
    audit["kept_context_eval_count"] = len(context_cases)
    audit["dropped_reason_counts"] = dict(sorted(reason_counts.items()))
    return main_cases, context_cases, audit


def chunk_variant_limits(variant: str) -> tuple[int, int]:
    if variant == "span_atomic":
        return 1_000_000, 1_000_000
    if variant == "section_small":
        return 200, 900
    if variant == "section_medium":
        return 550, 2_200
    raise ValueError(f"Unsupported chunk variant: {variant}")


def chunk_version_for_variant(variant: str) -> str:
    if variant not in {"span_atomic", "section_small", "section_medium"}:
        raise ValueError(f"Unsupported chunk variant: {variant}")
    return f"{variant}_v1"


def _chunk_row(
    *,
    domain: str,
    doc_id: str,
    doc_title: str,
    section: str,
    source: str,
    variant: str,
    chunk_index: int,
    units: list[dict[str, str]],
) -> dict[str, Any]:
    content = "\n\n".join(unit["text"] for unit in units).strip()
    span_ids = [unit["span_id"] for unit in units if unit.get("span_id")]
    return {
        "chunk_id": f"doc2dial_{domain}_{slugify(doc_id)}_{variant}_{chunk_index:04d}",
        "domain": domain,
        "doc_id": doc_id,
        "title": doc_title,
        "section": section,
        "source": source,
        "content": content,
        "tags": [section, doc_title],
        "chunk_type": "doc2dial_section_span_group",
        "span_ids": span_ids,
        "chunk_version": chunk_version_for_variant(variant),
        "char_count": len(content),
        "token_count_estimate": estimate_token_count(content),
    }


def build_gold_chunks_for_doc(
    doc: dict[str, Any],
    *,
    domain: str,
    variant: str,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    max_tokens, max_chars = chunk_variant_limits(variant)
    doc_id = str(doc.get("doc_id") or doc.get("title") or "document")
    doc_title = str(doc.get("title") or doc_id)
    source = f"IBM/doc2dial#{doc_id}"
    current_section = doc_title
    rows: list[dict[str, Any]] = []
    units: list[dict[str, str]] = []
    chunk_index = 1
    audit = {
        "doc_id": doc_id,
        "heading_span_count": 0,
        "empty_span_count": 0,
        "non_heading_span_count": 0,
        "chunk_count": 0,
        "span_ids_in_chunks": [],
    }

    def flush() -> None:
        nonlocal chunk_index, units
        if not units:
            return
        row = _chunk_row(
            domain=domain,
            doc_id=doc_id,
            doc_title=doc_title,
            section=current_section,
            source=source,
            variant=variant,
            chunk_index=chunk_index,
            units=units,
        )
        if not row["span_ids"]:
            raise ValueError(f"Chunk without span_ids generated for doc_id={doc_id}")
        rows.append(row)
        audit["span_ids_in_chunks"].extend(row["span_ids"])
        chunk_index += 1
        units = []

    for span in sorted_spans(doc.get("spans")):
        text = clean_text(span.get("text_sp"))
        if not text:
            audit["empty_span_count"] += 1
            continue
        if is_heading_span(span):
            flush()
            current_section = clean_text(span.get("title")) or text or doc_title
            audit["heading_span_count"] += 1
            continue
        span_id = str(span.get("id_sp") or "")
        if not span_id:
            audit["empty_span_count"] += 1
            continue
        audit["non_heading_span_count"] += 1
        unit = {"span_id": span_id, "text": text}
        if variant == "span_atomic":
            flush()
            units = [unit]
            flush()
            continue
        next_content = "\n\n".join([*(item["text"] for item in units), text]).strip()
        if units and (
            estimate_token_count(next_content) > max_tokens or len(next_content) > max_chars
        ):
            flush()
        units.append(unit)

    flush()
    audit["chunk_count"] = len(rows)
    return rows, audit


def build_gold_chunks(
    *,
    doc_json: Path,
    domains: tuple[str, ...],
    variant: str,
) -> tuple[dict[str, list[dict[str, Any]]], dict[str, Any]]:
    doc_index = load_doc_index(doc_json, domains)
    chunks_by_domain: dict[str, list[dict[str, Any]]] = {}
    audit: dict[str, Any] = {
        "source_doc_json": str(doc_json),
        "domains": list(domains),
        "variant": variant,
        "chunk_version": chunk_version_for_variant(variant),
        "by_domain": {},
    }
    for domain in domains:
        rows: list[dict[str, Any]] = []
        domain_audit = {
            "doc_count": len(doc_index[domain]),
            "chunk_count": 0,
            "heading_span_count": 0,
            "empty_span_count": 0,
            "non_heading_span_count": 0,
            "doc_audits": [],
        }
        for doc in doc_index[domain].values():
            doc_rows, doc_audit = build_gold_chunks_for_doc(doc, domain=domain, variant=variant)
            rows.extend(doc_rows)
            domain_audit["heading_span_count"] += int(doc_audit["heading_span_count"])
            domain_audit["empty_span_count"] += int(doc_audit["empty_span_count"])
            domain_audit["non_heading_span_count"] += int(doc_audit["non_heading_span_count"])
            domain_audit["doc_audits"].append(doc_audit)
        domain_audit["chunk_count"] = len(rows)
        chunks_by_domain[domain] = rows
        audit["by_domain"][domain] = domain_audit
    return chunks_by_domain, audit


def load_raw_chunks(paths: tuple[Path, ...]) -> dict[str, dict[str, Any]]:
    rows: dict[str, dict[str, Any]] = {}
    for path in paths:
        with path.open("r", encoding="utf-8") as handle:
            for line in handle:
                cleaned = line.strip()
                if cleaned:
                    row = json.loads(cleaned)
                    rows[str(row["chunk_id"])] = row
    return rows


def hit_payload(hit: RetrievalHit, raw_row: dict[str, Any]) -> dict[str, Any]:
    payload = hit.to_dict()
    payload["doc_id"] = str(raw_row.get("doc_id", ""))
    payload["section"] = str(raw_row.get("section", ""))
    payload["span_ids"] = [str(item) for item in raw_row.get("span_ids", []) or []]
    payload["token_count_estimate"] = raw_row.get("token_count_estimate", "")
    return payload


def chunk_variant_path(domain: str, variant: str) -> Path:
    return REPO_ROOT / "data" / "knowledge" / "doc2dial_gold" / domain / f"chunks_{variant}_v1.jsonl"


def specs_for_chunk_variant(
    specs: dict[str, DomainSpec],
    *,
    chunk_variant: str,
    top_k: int,
    bm25_candidate_k: int | None = None,
    dense_candidate_k: int | None = None,
    rrf_rank_constant: int | None = None,
) -> dict[str, DomainSpec]:
    next_specs: dict[str, DomainSpec] = {}
    for domain, spec in specs.items():
        next_specs[domain] = replace(
            spec,
            knowledge_source_paths=(chunk_variant_path(domain, chunk_variant),),
            retrieval_top_k=top_k,
            bm25_candidate_k=bm25_candidate_k if bm25_candidate_k is not None else spec.bm25_candidate_k,
            dense_candidate_k=dense_candidate_k if dense_candidate_k is not None else spec.dense_candidate_k,
            rrf_rank_constant=rrf_rank_constant if rrf_rank_constant is not None else spec.rrf_rank_constant,
            min_retrieval_score=0.0,
        )
    return next_specs


def run_gold_retrieval_cases(
    cases: list[dict[str, Any]],
    specs: dict[str, DomainSpec],
    *,
    embedding_backend: str,
    retrieval_variant: str | None,
    rerank_backend: str,
    sentence_transformer_model: str,
    dense_index_backend: str,
    top_k: int,
    cross_encoder_model: str,
    cross_encoder_batch_size: int,
    cross_encoder_top_n: int,
    cross_encoder_fusion_weight: float,
) -> list[dict[str, Any]]:
    retrievers: dict[str, DomainRetriever] = {}
    raw_by_domain = {
        domain: load_raw_chunks(spec.knowledge_source_paths)
        for domain, spec in specs.items()
    }

    def retriever_for(domain: str) -> DomainRetriever:
        if domain not in retrievers:
            retrievers[domain] = DomainRetriever.from_spec(
                specs[domain],
                build_embedder(
                    backend=embedding_backend,
                    sentence_transformer_model=sentence_transformer_model,
                ),
                reranker=build_reranker(
                    backend=rerank_backend,
                    cross_encoder_model=cross_encoder_model,
                    cross_encoder_batch_size=cross_encoder_batch_size,
                    cross_encoder_top_n=cross_encoder_top_n,
                    cross_encoder_fusion_weight=cross_encoder_fusion_weight,
                    cpu_only=True,
                ),
                retrieval_variant=retrieval_variant,
                dense_index_backend=dense_index_backend,
            )
        return retrievers[domain]

    predictions: list[dict[str, Any]] = []
    for case in cases:
        domain = str(case["domain"])
        query = str(case.get("query", ""))
        started = time.perf_counter()
        hits = retriever_for(domain).retrieve(query, top_k=top_k)
        latency_ms = (time.perf_counter() - started) * 1000.0
        raw_rows = raw_by_domain[domain]
        top_hits = [hit_payload(hit, raw_rows.get(hit.chunk_id, {})) for hit in hits]
        predictions.append(
            {
                "id": case["id"],
                "domain": domain,
                "doc_id": case.get("doc_id", ""),
                "query": query,
                "gold_spans": list(case.get("gold_spans", []) or []),
                "retrieval_backend": retrieval_variant or embedding_backend,
                "rerank_backend": rerank_backend,
                "latency_ms": latency_ms,
                "top_hits": top_hits,
            }
        )
    return predictions


def _first_rank(
    hits: list[dict[str, Any]],
    predicate,
    *,
    top_k: int,
) -> int | None:
    for index, hit in enumerate(hits[:top_k], start=1):
        if predicate(hit):
            return index
    return None


def first_span_rank(case: dict[str, Any], hits: list[dict[str, Any]], *, top_k: int) -> int | None:
    gold_spans = {str(item) for item in case.get("gold_spans", []) or []}
    doc_id = str(case.get("doc_id", ""))
    return _first_rank(
        hits,
        lambda hit: str(hit.get("doc_id", "")) == doc_id
        and bool(gold_spans & {str(item) for item in hit.get("span_ids", []) or []}),
        top_k=top_k,
    )


def first_doc_rank(case: dict[str, Any], hits: list[dict[str, Any]], *, top_k: int) -> int | None:
    doc_id = str(case.get("doc_id", ""))
    return _first_rank(hits, lambda hit: str(hit.get("doc_id", "")) == doc_id, top_k=top_k)


def percentile(values: list[float], pct: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    if len(ordered) == 1:
        return ordered[0]
    index = (len(ordered) - 1) * pct
    lower = math.floor(index)
    upper = math.ceil(index)
    if lower == upper:
        return ordered[int(index)]
    weight = index - lower
    return ordered[lower] * (1 - weight) + ordered[upper] * weight


def candidate_signature(hits: list[dict[str, Any]], *, top_k: int) -> set[str]:
    return {str(hit.get("chunk_id", "")) for hit in hits[:top_k]}


def compute_gold_metrics(
    cases: list[dict[str, Any]],
    predictions: list[dict[str, Any]],
    *,
    top_k: int = 20,
    baseline_predictions: list[dict[str, Any]] | None = None,
) -> tuple[list[dict[str, Any]], dict[str, float]]:
    prediction_index = {str(row["id"]): row for row in predictions}
    baseline_index = {str(row["id"]): row for row in baseline_predictions or []}
    cutoffs = [cutoff for cutoff in (1, 5, 10, 20) if cutoff <= top_k]
    while 20 not in cutoffs and top_k >= 20:
        cutoffs.append(20)

    totals = {
        "case_count": float(len(cases)),
        "span_mrr": 0.0,
        "doc_hit_at_1": 0.0,
        "doc_hit_at_20": 0.0,
        "wrong_doc_top1_rate": 0.0,
        "empty_result_rate": 0.0,
        "rerank_changed_top1_rate": 0.0,
        "rerank_promoted_gold_count": 0.0,
        "rerank_demoted_gold_count": 0.0,
        "candidate_set_mismatch_count": 0.0,
    }
    for cutoff in (1, 5, 10, 20):
        totals[f"span_hit_at_{cutoff}"] = 0.0

    group_rows: dict[str, dict[str, float]] = defaultdict(lambda: defaultdict(float))
    details: list[dict[str, Any]] = []
    latencies: list[float] = []

    for case in cases:
        pred = prediction_index.get(str(case["id"]), {})
        hits = list(pred.get("top_hits", []) or [])
        span_rank = first_span_rank(case, hits, top_k=top_k)
        doc_rank = first_doc_rank(case, hits, top_k=top_k)
        latency = float(pred.get("latency_ms") or 0.0)
        latencies.append(latency)
        if span_rank is not None:
            totals["span_mrr"] += 1.0 / span_rank
        for cutoff in (1, 5, 10, 20):
            if span_rank is not None and span_rank <= cutoff:
                totals[f"span_hit_at_{cutoff}"] += 1.0
        if doc_rank == 1:
            totals["doc_hit_at_1"] += 1.0
        if doc_rank is not None and doc_rank <= 20:
            totals["doc_hit_at_20"] += 1.0
        if not hits:
            totals["empty_result_rate"] += 1.0
        elif str(hits[0].get("doc_id", "")) != str(case.get("doc_id", "")):
            totals["wrong_doc_top1_rate"] += 1.0

        baseline = baseline_index.get(str(case["id"]), {})
        baseline_hits = list(baseline.get("top_hits", []) or [])
        baseline_rank = first_span_rank(case, baseline_hits, top_k=top_k) if baseline_hits else None
        if baseline_hits:
            if (baseline_hits[0].get("chunk_id") if baseline_hits else "") != (hits[0].get("chunk_id") if hits else ""):
                totals["rerank_changed_top1_rate"] += 1.0
            if span_rank is not None and (baseline_rank is None or span_rank < baseline_rank):
                totals["rerank_promoted_gold_count"] += 1.0
            if baseline_rank is not None and (span_rank is None or span_rank > baseline_rank):
                totals["rerank_demoted_gold_count"] += 1.0
            if candidate_signature(hits, top_k=top_k) != candidate_signature(baseline_hits, top_k=top_k):
                totals["candidate_set_mismatch_count"] += 1.0

        group_keys = [
            f"by_domain.{case.get('domain', '')}",
            f"by_da.{case.get('da', '')}",
            f"by_has_dialog_history.{str(bool(case.get('has_dialog_history') or case.get('dialog_history'))).lower()}",
        ]
        for group_key in group_keys:
            group = group_rows[group_key]
            group["case_count"] += 1.0
            if span_rank == 1:
                group["span_hit_at_1"] += 1.0
            if span_rank is not None and span_rank <= 20:
                group["span_hit_at_20"] += 1.0
                group["span_mrr"] += 1.0 / span_rank

        details.append(
            {
                "id": case["id"],
                "domain": case.get("domain", ""),
                "doc_id": case.get("doc_id", ""),
                "query": case.get("query", ""),
                "gold_spans": case.get("gold_spans", []),
                "matched_rank": span_rank or "",
                "doc_matched_rank": doc_rank or "",
                "span_hit_at_1": span_rank == 1,
                "span_hit_at_5": span_rank is not None and span_rank <= 5,
                "span_hit_at_20": span_rank is not None and span_rank <= 20,
                "baseline_matched_rank": baseline_rank or "",
                "top_hit_chunk_id": hits[0].get("chunk_id", "") if hits else "",
                "top_hit_doc_id": hits[0].get("doc_id", "") if hits else "",
                "failure_reason": ""
                if span_rank is not None
                else ("empty_result" if not hits else "gold_span_not_in_top_k"),
                "top_hits": hits,
            }
        )

    denominator = len(cases) or 1
    metrics: dict[str, float] = {
        key: value / denominator
        for key, value in totals.items()
        if key.endswith("_rate") or key.startswith("span_hit") or key in {"span_mrr", "doc_hit_at_1", "doc_hit_at_20"}
    }
    metrics["case_count"] = float(len(cases))
    metrics["rerank_promoted_gold_count"] = totals["rerank_promoted_gold_count"]
    metrics["rerank_demoted_gold_count"] = totals["rerank_demoted_gold_count"]
    metrics["candidate_set_mismatch_count"] = totals["candidate_set_mismatch_count"]
    metrics["avg_latency_ms"] = sum(latencies) / (len(latencies) or 1)
    metrics["p95_latency_ms"] = percentile(latencies, 0.95)

    for group_key, row in sorted(group_rows.items()):
        count = row["case_count"] or 1.0
        safe_key = re.sub(r"[^0-9A-Za-z_.-]+", "_", group_key)
        metrics[f"{safe_key}.case_count"] = row["case_count"]
        metrics[f"{safe_key}.span_hit_at_1"] = row["span_hit_at_1"] / count
        metrics[f"{safe_key}.span_hit_at_20"] = row["span_hit_at_20"] / count
        metrics[f"{safe_key}.span_mrr"] = row["span_mrr"] / count

    return details, metrics


def chunk_quality_stats(specs: dict[str, DomainSpec], cases: list[dict[str, Any]]) -> dict[str, float]:
    rows: list[dict[str, Any]] = []
    chunks_by_domain_doc: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)
    for spec in specs.values():
        for row in load_raw_chunks(spec.knowledge_source_paths).values():
            rows.append(row)
            chunks_by_domain_doc[(str(row.get("domain", "")), str(row.get("doc_id", "")))].append(row)

    token_counts = [float(row.get("token_count_estimate") or estimate_token_count(str(row.get("content", "")))) for row in rows]
    too_short = sum(1 for value in token_counts if value < 8)
    covered = 0
    missing: list[dict[str, Any]] = []
    for case in cases:
        gold = {str(item) for item in case.get("gold_spans", []) or []}
        chunks = chunks_by_domain_doc.get((str(case.get("domain", "")), str(case.get("doc_id", ""))), [])
        if any(gold & {str(item) for item in chunk.get("span_ids", []) or []} for chunk in chunks):
            covered += 1
        else:
            missing.append(
                {
                    "id": case.get("id", ""),
                    "domain": case.get("domain", ""),
                    "doc_id": case.get("doc_id", ""),
                    "gold_spans": list(gold),
                }
            )
    denominator = len(rows) or 1
    return {
        "chunk_count": float(len(rows)),
        "avg_chunk_tokens": sum(token_counts) / denominator,
        "p95_chunk_tokens": percentile(token_counts, 0.95),
        "too_short_chunk_rate": too_short / denominator,
        "gold_span_chunk_coverage": covered / (len(cases) or 1),
        "gold_span_dropped_count": float(len(missing)),
    }
