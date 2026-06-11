from __future__ import annotations

import argparse
import time
from pathlib import Path

from src.rag.reranker import CrossEncoderReranker, build_reranker
from src.runtime.types import RetrievalHit
from src.eval.doc2dial_gold_utils import (
    compute_gold_metrics,
    load_jsonl,
    repo_path,
    run_gold_retrieval_cases,
    specs_for_chunk_variant,
    write_csv,
    write_jsonl,
)
from src.runtime.config_loader import REPO_ROOT, load_domain_specs


DEFAULT_OUTPUT_DIR = REPO_ROOT / "reports" / "experiments" / "doc2dial_gold" / "rerank_ablation"
RERANK_VARIANTS = ["none", "lexical", "cross-encoder", "cross_encoder_raw", "cross_encoder_top10", "cross_encoder_fused"]
RETRIEVAL_VARIANT_CONFIGS = {
    "tfidf": {"embedding_backend": "tfidf", "retrieval_variant": None},
    "bm25_only": {"embedding_backend": "tfidf", "retrieval_variant": "bm25_only"},
    "dense_only": {"embedding_backend": "hybrid", "retrieval_variant": "dense_only"},
    "hybrid_rrf": {"embedding_backend": "hybrid", "retrieval_variant": "hybrid_rrf"},
}


def _hit_to_retrieval_hit(hit: dict) -> RetrievalHit:
    return RetrievalHit(
        chunk_id=str(hit.get("chunk_id", "")),
        domain=str(hit.get("domain", "")),
        title=str(hit.get("title", "")),
        source=str(hit.get("source", "")),
        content=str(hit.get("content", "")),
        score=float(hit.get("score") or 0.0),
        raw_score=float(hit.get("raw_score") if hit.get("raw_score") is not None else hit.get("score") or 0.0),
        tags=tuple(str(item) for item in hit.get("tags", []) or []),
        retrieval_backend=str(hit.get("retrieval_backend", "")),
        score_components={
            str(key): float(value)
            for key, value in (hit.get("score_components", {}) or {}).items()
            if isinstance(value, int | float)
        },
    )


def _merge_hit_payload(original: dict, hit: RetrievalHit) -> dict:
    payload = dict(original)
    payload.update(hit.to_dict())
    payload["doc_id"] = original.get("doc_id", "")
    payload["section"] = original.get("section", "")
    payload["span_ids"] = list(original.get("span_ids", []) or [])
    payload["token_count_estimate"] = original.get("token_count_estimate", "")
    return payload


def _apply_lexical_rerank(baseline_predictions: list[dict]) -> list[dict]:
    reranker = build_reranker("lexical")
    predictions: list[dict] = []
    for prediction in baseline_predictions:
        original_hits = list(prediction.get("top_hits", []) or [])
        hits = [_hit_to_retrieval_hit(hit) for hit in original_hits]
        by_chunk_id = {str(hit.get("chunk_id", "")): hit for hit in original_hits}
        started = time.perf_counter()
        reranked = reranker.rerank(str(prediction.get("query", "")), hits)
        rerank_latency_ms = (time.perf_counter() - started) * 1000.0
        predictions.append(
            {
                **prediction,
                "rerank_backend": "lexical",
                "latency_ms": float(prediction.get("latency_ms") or 0.0) + rerank_latency_ms,
                "top_hits": [
                    _merge_hit_payload(by_chunk_id[hit.chunk_id], hit)
                    for hit in reranked
                ],
            }
        )
    return predictions


def _score_cross_encoder_candidates(
    baseline_predictions: list[dict],
    *,
    cross_encoder_model: str,
    cross_encoder_batch_size: int,
) -> tuple[dict[str, list[float]], dict[str, float]]:
    scorer = CrossEncoderReranker(
        cross_encoder_model,
        backend_name="cross-encoder",
        batch_size=cross_encoder_batch_size,
        cpu_only=True,
    )
    scores_by_id: dict[str, list[float]] = {}
    latency_by_id: dict[str, float] = {}
    for prediction in baseline_predictions:
        hits = [_hit_to_retrieval_hit(hit) for hit in prediction.get("top_hits", []) or []]
        started = time.perf_counter()
        scores_by_id[str(prediction["id"])] = scorer._score_hits(str(prediction.get("query", "")), hits)
        latency_by_id[str(prediction["id"])] = (time.perf_counter() - started) * 1000.0
    return scores_by_id, latency_by_id


def _apply_cross_encoder_rerank(
    baseline_predictions: list[dict],
    *,
    variant: str,
    scores_by_id: dict[str, list[float]],
    latency_by_id: dict[str, float],
    top_n: int,
    fusion_weight: float,
) -> list[dict]:
    predictions: list[dict] = []
    for prediction in baseline_predictions:
        original_hits = [dict(hit) for hit in prediction.get("top_hits", []) or []]
        scores = scores_by_id.get(str(prediction["id"]), [])
        candidate_count = min(top_n if variant == "cross_encoder_top10" else len(original_hits), len(original_hits))
        candidates = original_hits[:candidate_count]
        tail = original_hits[candidate_count:]
        max_raw = max((float(hit.get("raw_score") if hit.get("raw_score") is not None else hit.get("score") or 0.0) for hit in candidates), default=0.0)
        scored: list[tuple[float, int, dict]] = []
        for index, hit in enumerate(candidates):
            original_score = float(hit.get("raw_score") if hit.get("raw_score") is not None else hit.get("score") or 0.0)
            normalized_original = original_score / max_raw if max_raw > 0.0 else original_score
            cross_score = float(scores[index]) if index < len(scores) else 0.0
            final_score = (
                fusion_weight * cross_score + (1.0 - fusion_weight) * normalized_original
                if variant == "cross_encoder_fused"
                else cross_score
            )
            next_hit = dict(hit)
            next_components = dict(next_hit.get("score_components", {}) or {})
            next_components.update(
                {
                    "cross_encoder_score": cross_score,
                    "original_retrieval_score": original_score,
                    "normalized_original_retrieval_score": normalized_original,
                    "final_rerank_score": final_score,
                }
            )
            next_hit["score"] = final_score
            next_hit["raw_score"] = original_score
            next_hit["score_components"] = next_components
            scored.append((final_score, index, next_hit))
        scored.sort(key=lambda item: (item[0], -item[1]), reverse=True)
        rerank_latency_ms = latency_by_id.get(str(prediction["id"]), 0.0)
        if variant == "cross_encoder_top10" and original_hits:
            rerank_latency_ms *= candidate_count / len(original_hits)
        predictions.append(
            {
                **prediction,
                "rerank_backend": variant,
                "latency_ms": float(prediction.get("latency_ms") or 0.0) + rerank_latency_ms,
                "top_hits": [hit for _, _, hit in scored] + tail,
            }
        )
    return predictions


def _run_variant(
    *,
    cases,
    specs,
    variant: str,
    retrieval_variant: str,
    sentence_transformer_model: str,
    dense_index_backend: str,
    top_k: int,
    cross_encoder_model: str,
    cross_encoder_batch_size: int,
    cross_encoder_top_n: int,
    cross_encoder_fusion_weight: float,
):
    retrieval_config = RETRIEVAL_VARIANT_CONFIGS[retrieval_variant]
    return run_gold_retrieval_cases(
        cases,
        specs,
        embedding_backend=str(retrieval_config["embedding_backend"]),
        retrieval_variant=retrieval_config["retrieval_variant"],
        rerank_backend=variant,
        sentence_transformer_model=sentence_transformer_model,
        dense_index_backend=dense_index_backend,
        top_k=top_k,
        cross_encoder_model=cross_encoder_model,
        cross_encoder_batch_size=cross_encoder_batch_size,
        cross_encoder_top_n=cross_encoder_top_n,
        cross_encoder_fusion_weight=cross_encoder_fusion_weight,
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="Compare Doc2Dial gold rerank variants.")
    parser.add_argument("--cases", default="data/eval/doc2dial_gold_retrieval_validation_v1.jsonl")
    parser.add_argument("--domain-config-dir", default="configs/domains_doc2dial_gold")
    parser.add_argument("--chunk-variant", default="section_small", choices=["span_atomic", "section_small", "section_medium"])
    parser.add_argument("--retrieval-variant", default="hybrid_rrf", choices=list(RETRIEVAL_VARIANT_CONFIGS))
    parser.add_argument("--variants", nargs="+", default=["none", "lexical", "cross-encoder", "cross_encoder_top10", "cross_encoder_fused"], choices=RERANK_VARIANTS)
    parser.add_argument("--top-k", type=int, default=20)
    parser.add_argument("--bm25-candidate-k", type=int, default=20)
    parser.add_argument("--dense-candidate-k", type=int, default=20)
    parser.add_argument("--rrf-rank-constant", type=int, default=60)
    parser.add_argument("--sentence-transformer-model", default=str(REPO_ROOT / "models" / "bge-small-zh-v1.5"))
    parser.add_argument("--dense-index-backend", default="none", choices=["none", "faiss"])
    parser.add_argument("--cross-encoder-model", default=str(REPO_ROOT / "models" / "bge-reranker-base"))
    parser.add_argument("--cross-encoder-batch-size", type=int, default=8)
    parser.add_argument("--cross-encoder-top-n", type=int, default=10)
    parser.add_argument("--cross-encoder-fusion-weight", type=float, default=0.6)
    parser.add_argument("--output-dir", default=str(DEFAULT_OUTPUT_DIR))
    args = parser.parse_args()

    cases = load_jsonl(repo_path(args.cases))
    base_specs = load_domain_specs(repo_path(args.domain_config_dir))
    specs = specs_for_chunk_variant(
        base_specs,
        chunk_variant=args.chunk_variant,
        top_k=args.top_k,
        bm25_candidate_k=args.bm25_candidate_k,
        dense_candidate_k=args.dense_candidate_k,
        rrf_rank_constant=args.rrf_rank_constant,
    )
    output_dir = Path(args.output_dir)

    baseline_predictions = _run_variant(
        cases=cases,
        specs=specs,
        variant="none",
        retrieval_variant=args.retrieval_variant,
        sentence_transformer_model=args.sentence_transformer_model,
        dense_index_backend=args.dense_index_backend,
        top_k=args.top_k,
        cross_encoder_model=args.cross_encoder_model,
        cross_encoder_batch_size=args.cross_encoder_batch_size,
        cross_encoder_top_n=args.cross_encoder_top_n,
        cross_encoder_fusion_weight=args.cross_encoder_fusion_weight,
    )

    comparison_rows: list[dict[str, float | str]] = []
    cross_scores = None
    if any(variant.startswith("cross") or variant == "cross-encoder" for variant in args.variants):
        cross_scores = _score_cross_encoder_candidates(
            baseline_predictions,
            cross_encoder_model=args.cross_encoder_model,
            cross_encoder_batch_size=args.cross_encoder_batch_size,
        )

    for variant in args.variants:
        if variant == "none":
            predictions = baseline_predictions
        elif variant == "lexical":
            predictions = _apply_lexical_rerank(baseline_predictions)
        elif variant.startswith("cross") or variant == "cross-encoder":
            assert cross_scores is not None
            predictions = _apply_cross_encoder_rerank(
                baseline_predictions,
                variant="cross_encoder_raw" if variant in {"cross-encoder", "cross_encoder_raw"} else variant,
                scores_by_id=cross_scores[0],
                latency_by_id=cross_scores[1],
                top_n=args.cross_encoder_top_n,
                fusion_weight=args.cross_encoder_fusion_weight,
            )
        else:
            predictions = _run_variant(
                cases=cases,
                specs=specs,
                variant=variant,
                retrieval_variant=args.retrieval_variant,
                sentence_transformer_model=args.sentence_transformer_model,
                dense_index_backend=args.dense_index_backend,
                top_k=args.top_k,
                cross_encoder_model=args.cross_encoder_model,
                cross_encoder_batch_size=args.cross_encoder_batch_size,
                cross_encoder_top_n=args.cross_encoder_top_n,
                cross_encoder_fusion_weight=args.cross_encoder_fusion_weight,
            )
        details, metrics = compute_gold_metrics(
            cases,
            predictions,
            top_k=args.top_k,
            baseline_predictions=baseline_predictions,
        )
        write_jsonl(output_dir / f"{variant}_predictions.jsonl", predictions)
        write_jsonl(output_dir / f"{variant}_details.jsonl", details)
        comparison_rows.append({"variant": variant, **metrics})

    comparison_path = output_dir / "comparison.csv"
    write_csv(comparison_path, comparison_rows)
    print("Doc2Dial gold rerank ablation finished.")
    print(comparison_path)
    for row in comparison_rows:
        print(
            f"{row['variant']}: "
            f"span_hit@1={float(row['span_hit_at_1']):.4f}, "
            f"span_hit@20={float(row['span_hit_at_20']):.4f}, "
            f"mrr={float(row['span_mrr']):.4f}, "
            f"changed_top1={float(row['rerank_changed_top1_rate']):.4f}"
        )


if __name__ == "__main__":
    main()
