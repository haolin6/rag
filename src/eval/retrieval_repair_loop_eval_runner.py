from __future__ import annotations

import argparse
import csv
import json
import time
from collections import Counter
from pathlib import Path
from typing import Any

from src.eval.doc2dial_gold_utils import (
    compute_gold_metrics,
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
from src.runtime.retrieval_repair import RetrievalRepairConfig, run_retrieval_repair
from src.runtime.types import DomainSpec, RetrievalHit


DEFAULT_CASES = REPO_ROOT / "data" / "eval" / "doc2dial_gold_retrieval_validation_context_v1.jsonl"
DEFAULT_METRICS_OUT = REPO_ROOT / "reports" / "experiments" / "retrieval_repair_context_report.csv"
DEFAULT_DETAILS_OUT = REPO_ROOT / "reports" / "experiments" / "retrieval_repair_context_details.jsonl"
DEFAULT_PREDICTIONS_OUT = REPO_ROOT / "reports" / "experiments" / "retrieval_repair_context_predictions.jsonl"


def _json(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True)


def _case_count_by_domain(cases: list[dict[str, Any]]) -> dict[str, int]:
    return dict(sorted(Counter(str(case.get("domain", "")) for case in cases).items()))


def _read_metrics_csv(path: Path) -> dict[str, str]:
    if not path.exists():
        return {}
    rows: dict[str, str] = {}
    with path.open("r", encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        if "metric" in (reader.fieldnames or []) and "value" in (reader.fieldnames or []):
            for row in reader:
                rows[str(row.get("metric", ""))] = str(row.get("value", ""))
            return rows
        handle.seek(0)
        reader = csv.DictReader(handle)
        for row in reader:
            rows.update({key: str(value) for key, value in row.items()})
            break
    return rows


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


def _domain_paths(specs: dict[str, DomainSpec]) -> dict[str, str]:
    return {
        domain: str(spec.knowledge_source_paths[0])
        for domain, spec in sorted(specs.items())
        if spec.knowledge_source_paths
    }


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
            raise ValueError(
                f"{domain} requested chunk_variant={chunk_variant} but actual path is {path}"
            )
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


def _prediction_base(case: dict[str, Any], args: argparse.Namespace, actual_path: str) -> dict[str, Any]:
    return {
        "id": case["id"],
        "domain": case.get("domain", ""),
        "doc_id": case.get("doc_id", ""),
        "query": case.get("query", ""),
        "dialog_history": list(case.get("dialog_history", []) or []),
        "has_dialog_history": bool(case.get("has_dialog_history") or case.get("dialog_history")),
        "is_context_dependent": bool(case.get("is_context_dependent", False)),
        "case_category": case.get("case_category", ""),
        "gold_spans": list(case.get("gold_spans", []) or []),
        "mode": args.mode,
        "requested_chunk_variant": args.chunk_variant,
        "actual_knowledge_source_path": actual_path,
        "retrieval_backend": args.retrieval_variant or args.embedding_backend,
        "embedding_backend": args.embedding_backend,
        "rerank_backend": args.rerank_backend,
    }


def _top_hits(
    hits: list[RetrievalHit],
    raw_rows: dict[str, dict[str, Any]],
) -> list[dict[str, Any]]:
    return [hit_payload(hit, raw_rows.get(hit.chunk_id, {})) for hit in hits]


def run_cases(
    *,
    cases: list[dict[str, Any]],
    specs: dict[str, DomainSpec],
    retrievers: dict[str, DomainRetriever],
    args: argparse.Namespace,
) -> list[dict[str, Any]]:
    raw_by_domain = {
        domain: load_raw_chunks(spec.knowledge_source_paths)
        for domain, spec in specs.items()
    }
    actual_paths = _domain_paths(specs)
    predictions: list[dict[str, Any]] = []
    for case in cases:
        domain = str(case["domain"])
        query = str(case.get("query", ""))
        retriever = retrievers[domain]
        spec = specs[domain]
        if args.mode == "current_query_only":
            started = time.perf_counter()
            hits = retriever.retrieve(query, top_k=args.top_k)
            latency_ms = (time.perf_counter() - started) * 1000.0
            predictions.append(
                {
                    **_prediction_base(case, args, actual_paths[domain]),
                    "retrieval_query": query,
                    "latency_ms": latency_ms,
                    "top_hits": _top_hits(hits, raw_by_domain[domain]),
                    "trace": [
                        {
                            "stage": "current_query_only_retrieval",
                            "retrieval_query": query,
                            "hit_count": len(hits),
                        }
                    ],
                    "attempt_count": 1,
                    "history_used": False,
                    "query_sufficiency": "",
                }
            )
            continue

        def retrieve(candidate_query: str) -> list[RetrievalHit]:
            return retriever.retrieve(candidate_query, top_k=args.top_k)

        result = run_retrieval_repair(
            query=query,
            dialog_history=tuple(case.get("dialog_history", []) or []),
            domain=domain,
            retrieve=retrieve,
            min_retrieval_score=args.repair_min_retrieval_score,
            query_expansion_mode=args.query_expansion_mode,
            query_rewrite_backend=args.query_rewrite_backend,
            config=RetrievalRepairConfig(
                enabled=True,
                max_retrieval_attempts=args.max_retrieval_attempts,
                accept_repair_score_delta=args.accept_repair_score_delta,
            ),
            retriever_backend=args.embedding_backend,
            retriever_notes=[f"rerank={args.rerank_backend}"],
        )
        history_used = any(attempt.attempt_type == "history_contextualized_query" for attempt in result.attempts)
        predictions.append(
            {
                **_prediction_base(case, args, actual_paths[domain]),
                "retrieval_query": result.retrieval_query,
                "latency_ms": sum(attempt.latency_ms for attempt in result.attempts),
                "top_hits": _top_hits(result.hits, raw_by_domain[domain]),
                "trace": list(result.trace),
                "attempt_count": result.attempt_count,
                "attempt_types": [attempt.attempt_type for attempt in result.attempts],
                "history_used": history_used,
                "query_sufficiency": result.query_sufficiency.status if result.query_sufficiency else "",
                "retrieval_repair_status": result.status,
            }
        )
    return predictions


def _augment_details(
    details: list[dict[str, Any]],
    predictions: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    pred_by_id = {str(pred["id"]): pred for pred in predictions}
    rows: list[dict[str, Any]] = []
    for detail in details:
        pred = pred_by_id.get(str(detail["id"]), {})
        rows.append(
            {
                **detail,
                "requested_chunk_variant": pred.get("requested_chunk_variant", ""),
                "actual_knowledge_source_path": pred.get("actual_knowledge_source_path", ""),
                "mode": pred.get("mode", ""),
                "case_category": pred.get("case_category", ""),
                "has_dialog_history": pred.get("has_dialog_history", False),
                "is_context_dependent": pred.get("is_context_dependent", False),
                "attempt_count": pred.get("attempt_count", ""),
                "attempt_types": pred.get("attempt_types", []),
                "history_used": pred.get("history_used", False),
                "query_sufficiency": pred.get("query_sufficiency", ""),
                "retrieval_repair_status": pred.get("retrieval_repair_status", ""),
                "trace": pred.get("trace", []),
            }
        )
    return rows


def _trace_metrics(cases: list[dict[str, Any]], predictions: list[dict[str, Any]]) -> dict[str, Any]:
    pred_by_id = {str(pred["id"]): pred for pred in predictions}
    trace_complete = 0
    context_total = 0
    context_history_used = 0
    standalone_total = 0
    standalone_history_used = 0
    attempt_counts: Counter[str] = Counter()
    for case in cases:
        pred = pred_by_id[str(case["id"])]
        trace = list(pred.get("trace", []) or [])
        stages = {str(item.get("stage", "")) for item in trace if isinstance(item, dict)}
        if pred.get("mode") == "repair_loop":
            trace_complete += int({"retrieval_repair_start", "retrieval_attempt", "retrieval_repair_summary"} <= stages)
        else:
            trace_complete += int(bool(trace))
        history_used = bool(pred.get("history_used", False))
        query_sufficiency = str(pred.get("query_sufficiency", ""))
        if bool(case.get("is_context_dependent", False)):
            context_total += 1
            context_history_used += int(history_used)
        if query_sufficiency == "standalone":
            standalone_total += 1
            standalone_history_used += int(history_used)
        attempt_counts[str(pred.get("attempt_count", 0))] += 1
    return {
        "trace_complete_rate": trace_complete / (len(predictions) or 1),
        "history_resolution_accuracy": context_history_used / (context_total or 1),
        "wrong_history_injection_rate": standalone_history_used / (standalone_total or 1),
        "unnecessary_history_rate": standalone_history_used / (standalone_total or 1),
        "context_dependent_denominator": context_total,
        "standalone_denominator": standalone_total,
        "unnecessary_history_triggered": f"{standalone_history_used}/{standalone_total}",
        "attempt_count_distribution": _json(dict(sorted(attempt_counts.items()))),
    }


def _baseline_comparison(
    *,
    cases: list[dict[str, Any]],
    current_metrics: dict[str, Any],
    baseline_metrics_path: str,
    baseline_details_path: str,
) -> dict[str, Any]:
    if not baseline_metrics_path and not baseline_details_path:
        return {}

    baseline_metrics = _read_metrics_csv(repo_path(baseline_metrics_path))
    baseline_details = load_jsonl(repo_path(baseline_details_path)) if baseline_details_path else []
    current_case_ids = {str(case["id"]) for case in cases}
    baseline_case_ids = {str(row.get("id", "")) for row in baseline_details}
    baseline_case_count_by_domain = _case_count_by_domain(baseline_details)
    current_case_count_by_domain = _case_count_by_domain(cases)
    baseline_span_mrr = float(baseline_metrics.get("span_mrr", "0") or 0)
    current_span_mrr = float(current_metrics.get("span_mrr", 0) or 0)
    baseline_hit20 = float(baseline_metrics.get("span_hit_at_20", "0") or 0)
    current_hit20 = float(current_metrics.get("span_hit_at_20", 0) or 0)
    return {
        "baseline_metrics_path": baseline_metrics_path,
        "baseline_details_path": baseline_details_path,
        "baseline_cases_path": baseline_metrics.get("cases_path", ""),
        "current_cases_path": "",
        "baseline_case_count_by_domain": _json(baseline_case_count_by_domain),
        "current_case_count_by_domain": _json(current_case_count_by_domain),
        "case_id_set_match": current_case_ids == baseline_case_ids,
        "delta_span_mrr": current_span_mrr - baseline_span_mrr,
        "delta_span_hit_at_20": current_hit20 - baseline_hit20,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Evaluate bounded retrieval repair on Doc2Dial gold cases.")
    parser.add_argument("--cases", default=str(DEFAULT_CASES))
    parser.add_argument("--mode", choices=["current_query_only", "repair_loop"], default="repair_loop")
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
    parser.add_argument("--query-expansion-mode", default="adaptive", choices=["none", "routing-only", "retrieval-only", "adaptive", "full"])
    parser.add_argument("--query-rewrite-backend", default="rules", choices=["none", "rules"])
    parser.add_argument("--max-retrieval-attempts", type=int, default=3)
    parser.add_argument("--repair-min-retrieval-score", type=float, default=0.18)
    parser.add_argument("--accept-repair-score-delta", type=float, default=0.2)
    parser.add_argument("--cross-encoder-model", default=str(REPO_ROOT / "models" / "bge-reranker-base"))
    parser.add_argument("--cross-encoder-batch-size", type=int, default=8)
    parser.add_argument("--cross-encoder-top-n", type=int, default=10)
    parser.add_argument("--cross-encoder-fusion-weight", type=float, default=0.6)
    parser.add_argument("--baseline-metrics-path", default="")
    parser.add_argument("--baseline-details-path", default="")
    parser.add_argument("--metrics-out", default=str(DEFAULT_METRICS_OUT))
    parser.add_argument("--details-out", default=str(DEFAULT_DETAILS_OUT))
    parser.add_argument("--predictions-out", default=str(DEFAULT_PREDICTIONS_OUT))
    parser.add_argument("--limit", type=int, default=0, help="Optional smoke limit; omit for full acceptance runs.")
    args = parser.parse_args()

    cases = load_jsonl(repo_path(args.cases))
    if args.limit:
        cases = cases[: args.limit]
    base_specs = load_domain_specs(repo_path(args.domain_config_dir))
    specs = specs_for_chunk_variant(
        base_specs,
        chunk_variant=args.chunk_variant,
        top_k=args.top_k,
        bm25_candidate_k=args.bm25_candidate_k,
        dense_candidate_k=args.dense_candidate_k,
        rrf_rank_constant=args.rrf_rank_constant,
    )
    _validate_specs(cases=cases, specs=specs, chunk_variant=args.chunk_variant)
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
    predictions = run_cases(cases=cases, specs=specs, retrievers=retrievers, args=args)
    baseline_predictions = (
        load_jsonl(repo_path(args.baseline_details_path)) if args.baseline_details_path else None
    )
    details, metrics = compute_gold_metrics(
        cases,
        predictions,
        top_k=args.top_k,
        baseline_predictions=baseline_predictions,
    )
    augmented_details = _augment_details(details, predictions)
    trace_metrics = _trace_metrics(cases, predictions)
    metadata = {
        "mode": args.mode,
        "cases_path": str(repo_path(args.cases)),
        "actual_domain_config_dir": str(repo_path(args.domain_config_dir)),
        "domains_loaded": _json(sorted(specs)),
        "case_count_by_domain": _json(_case_count_by_domain(cases)),
        "requested_chunk_variant": args.chunk_variant,
        "actual_knowledge_source_paths_by_domain": _json(_domain_paths(specs)),
        "embedding_backend": args.embedding_backend,
        "retrieval_backend": args.retrieval_variant or args.embedding_backend,
        "rerank_backend": args.rerank_backend,
        "top_k": args.top_k,
        "limit": args.limit,
    }
    comparison = _baseline_comparison(
        cases=cases,
        current_metrics={**metrics, **trace_metrics},
        baseline_metrics_path=args.baseline_metrics_path,
        baseline_details_path=args.baseline_details_path,
    )
    if comparison:
        comparison["current_cases_path"] = str(repo_path(args.cases))

    write_jsonl(Path(args.predictions_out), predictions)
    write_jsonl(Path(args.details_out), augmented_details)
    _write_metrics_csv(Path(args.metrics_out), {**metadata, **metrics, **trace_metrics, **comparison})

    print("Retrieval repair loop evaluation finished.")
    print(args.metrics_out)
    print(f"mode: {args.mode}")
    print(f"case_count: {len(cases)}")
    print(f"span_hit_at_20: {float(metrics.get('span_hit_at_20', 0.0)):.4f}")
    print(f"span_mrr: {float(metrics.get('span_mrr', 0.0)):.4f}")
    print(f"trace_complete_rate: {float(trace_metrics.get('trace_complete_rate', 0.0)):.4f}")


if __name__ == "__main__":
    main()
