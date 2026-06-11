from __future__ import annotations

import argparse
import csv
import json
import time
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from src.eval.doc2dial_gold_utils import (
    first_span_rank,
    hit_payload,
    load_jsonl,
    load_raw_chunks,
    repo_path,
    specs_for_chunk_variant,
    write_jsonl,
)
from src.rag.embeddings import build_embedder
from src.rag.reranker import build_reranker
from src.rag.retriever import DomainRetriever
from src.runtime.config_loader import REPO_ROOT, load_domain_specs
from src.runtime.types import DomainSpec, RetrievalHit


DEFAULT_SOURCE_CASES = (
    "data/eval/doc2dial_gold_retrieval_validation_v1.jsonl",
    "data/eval/doc2dial_gold_retrieval_validation_context_v1.jsonl",
)
DEFAULT_OUT_DIR = REPO_ROOT / "reports" / "experiments" / "history_dependency"
MAIN_BUCKETS = {"history_required", "history_unneeded", "history_harmful"}


@dataclass(frozen=True)
class BucketVerdict:
    bucket: str
    reason: str


def selected_recent_history(dialog_history: list[str], *, max_history_turns: int) -> list[str]:
    cleaned = [str(item).strip() for item in dialog_history if str(item).strip()]
    return cleaned[-max_history_turns:]


def build_history_query(query: str, selected_history: list[str]) -> str:
    parts = [*selected_history, str(query).strip()]
    return " ".join(part for part in parts if part).strip()


def should_consider_case(case: dict[str, Any]) -> bool:
    return bool(case.get("dialog_history")) and bool(case.get("gold_spans"))


def classify_history_dependency(
    *,
    query_only_rank: int | None,
    history_rank: int | None,
    unneeded_top_k: int = 5,
    significant_drop: int = 5,
) -> BucketVerdict:
    if query_only_rank is None and history_rank is None:
        return BucketVerdict("retrieval_hard", "query_only_miss_and_history_miss")
    if query_only_rank is None and history_rank is not None:
        return BucketVerdict("history_required", "query_only_miss_history_hit")
    if query_only_rank is not None and history_rank is None:
        return BucketVerdict("history_harmful", "query_only_hit_history_miss")

    assert query_only_rank is not None
    assert history_rank is not None
    rank_delta = history_rank - query_only_rank
    if rank_delta >= significant_drop:
        return BucketVerdict("history_harmful", "history_rank_significantly_worse")
    if history_rank < query_only_rank:
        return BucketVerdict("history_helpful", "history_rank_improved")
    if query_only_rank <= unneeded_top_k:
        return BucketVerdict("history_unneeded", "query_only_topk_history_no_substantial_gain")
    return BucketVerdict("history_neutral", "query_only_hit_history_no_substantial_gain")


def _json(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True)


def _write_metrics_csv(path: Path, metrics: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(["metric", "value"])
        for key, value in metrics.items():
            if isinstance(value, float):
                writer.writerow([key, f"{value:.6f}"])
            else:
                writer.writerow([key, value])


def _load_source_cases(paths: list[str]) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    seen: set[str] = set()
    for path in paths:
        for row in load_jsonl(repo_path(path)):
            case_id = str(row.get("id", ""))
            if not case_id or case_id in seen:
                continue
            seen.add(case_id)
            rows.append(row)
    return rows


def _validate_specs(
    *,
    cases: list[dict[str, Any]],
    specs: dict[str, DomainSpec],
    chunk_variant: str,
) -> None:
    required_domains = {str(case.get("domain", "")) for case in cases}
    missing_domains = sorted(required_domains - set(specs))
    if missing_domains:
        raise ValueError(f"Cases reference domains not loaded from config: {missing_domains}")
    expected_name = f"chunks_{chunk_variant}_v1.jsonl"
    for domain in sorted(required_domains):
        paths = specs[domain].knowledge_source_paths
        if len(paths) != 1:
            raise ValueError(f"{domain} must resolve to exactly one Doc2Dial chunk path, got {paths}")
        path = paths[0]
        if expected_name not in path.name:
            raise ValueError(f"{domain} requested chunk_variant={chunk_variant} but actual path is {path}")
        if not path.exists():
            raise FileNotFoundError(f"Missing chunk file for {domain}: {path}")


def _build_retrievers(
    *,
    specs: dict[str, DomainSpec],
    embedding_backend: str,
    retrieval_variant: str | None,
    rerank_backend: str,
    sentence_transformer_model: str,
    dense_index_backend: str,
    cross_encoder_model: str,
    cross_encoder_batch_size: int,
    cross_encoder_top_n: int,
    cross_encoder_fusion_weight: float,
) -> dict[str, DomainRetriever]:
    retrievers: dict[str, DomainRetriever] = {}
    for domain, spec in specs.items():
        retrievers[domain] = DomainRetriever.from_spec(
            spec,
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
    return retrievers


def _top_hits(
    hits: list[RetrievalHit],
    raw_rows: dict[str, dict[str, Any]],
) -> list[dict[str, Any]]:
    return [hit_payload(hit, raw_rows.get(hit.chunk_id, {})) for hit in hits]


def build_bucket_rows(
    *,
    cases: list[dict[str, Any]],
    specs: dict[str, DomainSpec],
    retrievers: dict[str, DomainRetriever],
    top_k: int,
    max_history_turns: int,
    unneeded_top_k: int,
    significant_drop: int,
) -> list[dict[str, Any]]:
    raw_by_domain = {
        domain: load_raw_chunks(spec.knowledge_source_paths)
        for domain, spec in specs.items()
    }
    rows: list[dict[str, Any]] = []
    for case in cases:
        domain = str(case["domain"])
        query = str(case.get("query", ""))
        selected_history = selected_recent_history(
            list(case.get("dialog_history", []) or []),
            max_history_turns=max_history_turns,
        )
        history_query = build_history_query(query, selected_history)
        retriever = retrievers[domain]
        raw_rows = raw_by_domain[domain]

        started = time.perf_counter()
        query_hits = _top_hits(retriever.retrieve(query, top_k=top_k), raw_rows)
        query_latency_ms = (time.perf_counter() - started) * 1000.0

        started = time.perf_counter()
        history_hits = _top_hits(retriever.retrieve(history_query, top_k=top_k), raw_rows)
        history_latency_ms = (time.perf_counter() - started) * 1000.0

        query_rank = first_span_rank(case, query_hits, top_k=top_k)
        history_rank = first_span_rank(case, history_hits, top_k=top_k)
        verdict = classify_history_dependency(
            query_only_rank=query_rank,
            history_rank=history_rank,
            unneeded_top_k=unneeded_top_k,
            significant_drop=significant_drop,
        )
        rank_delta: int | str = (
            history_rank - query_rank
            if query_rank is not None and history_rank is not None
            else ""
        )
        rows.append(
            {
                **case,
                "history_dependency_bucket": verdict.bucket,
                "bucket": verdict.bucket,
                "bucket_reason": verdict.reason,
                "selected_history": selected_history,
                "history_recent4_query": history_query,
                "query_only_rank": query_rank or "",
                "history_rank": history_rank or "",
                "rank_delta": rank_delta,
                "query_only_top_hit_doc_id": query_hits[0].get("doc_id", "") if query_hits else "",
                "history_top_hit_doc_id": history_hits[0].get("doc_id", "") if history_hits else "",
                "query_only_top_hit_chunk_id": query_hits[0].get("chunk_id", "") if query_hits else "",
                "history_top_hit_chunk_id": history_hits[0].get("chunk_id", "") if history_hits else "",
                "query_only_latency_ms": query_latency_ms,
                "history_latency_ms": history_latency_ms,
                "counterfactual_top_k": top_k,
                "max_history_turns": max_history_turns,
                "unneeded_top_k": unneeded_top_k,
                "significant_drop": significant_drop,
            }
        )
    return rows


def _metrics(rows: list[dict[str, Any]], *, source_count: int, candidate_count: int) -> dict[str, Any]:
    bucket_counts = Counter(str(row.get("bucket", "")) for row in rows)
    metrics: dict[str, Any] = {
        "source_case_count": source_count,
        "candidate_case_count": candidate_count,
        "bucketed_case_count": len(rows),
        "bucket_counts": _json(dict(sorted(bucket_counts.items()))),
    }
    for bucket, count in sorted(bucket_counts.items()):
        bucket_rows = [row for row in rows if row.get("bucket") == bucket]
        metrics[f"by_bucket.{bucket}.case_count"] = count
        metrics[f"by_bucket.{bucket}.domain_counts"] = _json(
            dict(sorted(Counter(str(row.get("domain", "")) for row in bucket_rows).items()))
        )
    for domain, count in sorted(Counter(str(row.get("domain", "")) for row in rows).items()):
        metrics[f"by_domain.{domain}.case_count"] = count
    return metrics


def _eval_case_rows(rows: list[dict[str, Any]], bucket: str) -> list[dict[str, Any]]:
    return [row for row in rows if row.get("bucket") == bucket]


def main() -> None:
    parser = argparse.ArgumentParser(description="Bucket Doc2Dial history dependency cases by counterfactual retrieval.")
    parser.add_argument("--source-cases", nargs="+", default=list(DEFAULT_SOURCE_CASES))
    parser.add_argument("--domain-config-dir", default="configs/domains_doc2dial_gold")
    parser.add_argument("--chunk-variant", default="section_medium", choices=["span_atomic", "section_small", "section_medium"])
    parser.add_argument("--embedding-backend", default="tfidf", choices=["auto", "tfidf", "sentence-transformers", "hybrid"])
    parser.add_argument("--retrieval-variant", default="", choices=["", "bm25_only", "dense_only", "hybrid_rrf"])
    parser.add_argument("--rerank-backend", default="none", choices=["none", "lexical", "cross-encoder", "cross_encoder_raw", "cross_encoder_top10", "cross_encoder_fused"])
    parser.add_argument("--sentence-transformer-model", default=str(REPO_ROOT / "models" / "bge-small-zh-v1.5"))
    parser.add_argument("--dense-index-backend", default="none", choices=["none", "faiss"])
    parser.add_argument("--top-k", type=int, default=20)
    parser.add_argument("--bm25-candidate-k", type=int, default=20)
    parser.add_argument("--dense-candidate-k", type=int, default=20)
    parser.add_argument("--rrf-rank-constant", type=int, default=60)
    parser.add_argument("--cross-encoder-model", default=str(REPO_ROOT / "models" / "bge-reranker-base"))
    parser.add_argument("--cross-encoder-batch-size", type=int, default=8)
    parser.add_argument("--cross-encoder-top-n", type=int, default=10)
    parser.add_argument("--cross-encoder-fusion-weight", type=float, default=0.6)
    parser.add_argument("--max-history-turns", type=int, default=4)
    parser.add_argument("--unneeded-top-k", type=int, default=5)
    parser.add_argument("--significant-drop", type=int, default=5)
    parser.add_argument("--out-dir", default=str(DEFAULT_OUT_DIR))
    parser.add_argument("--required-out", default="data/eval/doc2dial_history_required_v1.jsonl")
    parser.add_argument("--unneeded-out", default="data/eval/doc2dial_history_unneeded_v1.jsonl")
    parser.add_argument("--harmful-out", default="data/eval/doc2dial_history_harmful_v1.jsonl")
    parser.add_argument("--limit", type=int, default=0, help="Optional smoke limit over filtered candidates.")
    args = parser.parse_args()

    source_cases = _load_source_cases(list(args.source_cases))
    candidates = [case for case in source_cases if should_consider_case(case)]
    if args.limit:
        candidates = candidates[: args.limit]

    base_specs = load_domain_specs(repo_path(args.domain_config_dir))
    specs = specs_for_chunk_variant(
        base_specs,
        chunk_variant=args.chunk_variant,
        top_k=args.top_k,
        bm25_candidate_k=args.bm25_candidate_k,
        dense_candidate_k=args.dense_candidate_k,
        rrf_rank_constant=args.rrf_rank_constant,
    )
    _validate_specs(cases=candidates, specs=specs, chunk_variant=args.chunk_variant)
    retrievers = _build_retrievers(
        specs=specs,
        embedding_backend=args.embedding_backend,
        retrieval_variant=args.retrieval_variant or None,
        rerank_backend=args.rerank_backend,
        sentence_transformer_model=args.sentence_transformer_model,
        dense_index_backend=args.dense_index_backend,
        cross_encoder_model=args.cross_encoder_model,
        cross_encoder_batch_size=args.cross_encoder_batch_size,
        cross_encoder_top_n=args.cross_encoder_top_n,
        cross_encoder_fusion_weight=args.cross_encoder_fusion_weight,
    )
    rows = build_bucket_rows(
        cases=candidates,
        specs=specs,
        retrievers=retrievers,
        top_k=args.top_k,
        max_history_turns=args.max_history_turns,
        unneeded_top_k=args.unneeded_top_k,
        significant_drop=args.significant_drop,
    )

    out_dir = repo_path(args.out_dir)
    write_jsonl(out_dir / "history_dependency_buckets_v1.jsonl", rows)
    _write_metrics_csv(
        out_dir / "history_dependency_bucket_report.csv",
        _metrics(rows, source_count=len(source_cases), candidate_count=len(candidates)),
    )
    write_jsonl(repo_path(args.required_out), _eval_case_rows(rows, "history_required"))
    write_jsonl(repo_path(args.unneeded_out), _eval_case_rows(rows, "history_unneeded"))
    write_jsonl(repo_path(args.harmful_out), _eval_case_rows(rows, "history_harmful"))

    counts = Counter(str(row.get("bucket", "")) for row in rows)
    print("History dependency bucket generation finished.")
    print(out_dir / "history_dependency_bucket_report.csv")
    print(f"source_case_count: {len(source_cases)}")
    print(f"candidate_case_count: {len(candidates)}")
    print(f"bucket_counts: {json.dumps(dict(sorted(counts.items())), ensure_ascii=False)}")


if __name__ == "__main__":
    main()
