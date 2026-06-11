from __future__ import annotations

import argparse
from pathlib import Path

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


DEFAULT_OUTPUT_DIR = REPO_ROOT / "reports" / "experiments" / "doc2dial_gold" / "retrieval_ablation"

VARIANT_CONFIGS = {
    "tfidf": {"embedding_backend": "tfidf", "retrieval_variant": None},
    "bm25_only": {"embedding_backend": "tfidf", "retrieval_variant": "bm25_only"},
    "dense_only": {"embedding_backend": "hybrid", "retrieval_variant": "dense_only"},
    "hybrid_rrf": {"embedding_backend": "hybrid", "retrieval_variant": "hybrid_rrf"},
}


def main() -> None:
    parser = argparse.ArgumentParser(description="Compare Doc2Dial gold rough retrieval variants.")
    parser.add_argument("--cases", default="data/eval/doc2dial_gold_retrieval_validation_v1.jsonl")
    parser.add_argument("--domain-config-dir", default="configs/domains_doc2dial_gold")
    parser.add_argument("--chunk-variant", default="section_small", choices=["span_atomic", "section_small", "section_medium"])
    parser.add_argument("--variants", nargs="+", default=list(VARIANT_CONFIGS), choices=list(VARIANT_CONFIGS))
    parser.add_argument("--top-k", type=int, default=20)
    parser.add_argument("--bm25-candidate-k", type=int, default=20)
    parser.add_argument("--dense-candidate-k", type=int, default=20)
    parser.add_argument("--rrf-rank-constant", type=int, default=60)
    parser.add_argument("--rerank-backend", default="none", choices=["none"])
    parser.add_argument("--sentence-transformer-model", default=str(REPO_ROOT / "models" / "bge-small-zh-v1.5"))
    parser.add_argument("--dense-index-backend", default="none", choices=["none", "faiss"])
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
    comparison_rows: list[dict[str, float | str]] = []
    for variant in args.variants:
        config = VARIANT_CONFIGS[variant]
        predictions = run_gold_retrieval_cases(
            cases,
            specs,
            embedding_backend=str(config["embedding_backend"]),
            retrieval_variant=config["retrieval_variant"],
            rerank_backend=args.rerank_backend,
            sentence_transformer_model=args.sentence_transformer_model,
            dense_index_backend=args.dense_index_backend,
            top_k=args.top_k,
            cross_encoder_model=str(REPO_ROOT / "models" / "bge-reranker-base"),
            cross_encoder_batch_size=8,
            cross_encoder_top_n=10,
            cross_encoder_fusion_weight=0.6,
        )
        details, metrics = compute_gold_metrics(cases, predictions, top_k=args.top_k)
        write_jsonl(output_dir / f"{variant}_predictions.jsonl", predictions)
        write_jsonl(output_dir / f"{variant}_details.jsonl", details)
        comparison_rows.append({"variant": variant, **metrics})

    comparison_path = output_dir / "comparison.csv"
    write_csv(comparison_path, comparison_rows)
    print("Doc2Dial gold retrieval ablation finished.")
    print(comparison_path)
    for row in comparison_rows:
        print(
            f"{row['variant']}: "
            f"span_hit@1={float(row['span_hit_at_1']):.4f}, "
            f"span_hit@20={float(row['span_hit_at_20']):.4f}, "
            f"mrr={float(row['span_mrr']):.4f}"
        )


if __name__ == "__main__":
    main()
