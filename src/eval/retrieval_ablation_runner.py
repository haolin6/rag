from __future__ import annotations

import argparse
import csv
from pathlib import Path

from src.eval.retrieval_natural_question_eval_runner import (
    DEFAULT_CASES,
    compute_metrics,
    load_jsonl,
    run_cases,
    write_jsonl,
)
from src.runtime.config_loader import DEFAULT_DOMAIN_CONFIG_DIR, REPO_ROOT, load_domain_specs


DEFAULT_OUTPUT_DIR = REPO_ROOT / "reports" / "experiments" / "retrieval_ablation"


VARIANT_CONFIGS = {
    "tfidf": {"embedding_backend": "tfidf", "retrieval_variant": None},
    "bm25_only": {"embedding_backend": "hybrid", "retrieval_variant": "bm25_only"},
    "dense_only": {"embedding_backend": "hybrid", "retrieval_variant": "dense_only"},
    "hybrid_rrf": {"embedding_backend": "hybrid", "retrieval_variant": "hybrid_rrf"},
}


def write_comparison_csv(path: Path, rows: list[dict[str, float | str]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fieldnames = [
        "variant",
        "case_count",
        "answerable_case_count",
        "boundary_case_count",
        "natural_answerable_hit_at_1",
        "natural_answerable_hit_at_k",
        "natural_mrr",
        "boundary_no_acceptable_hit_rate",
    ]
    extra = sorted({key for row in rows for key in row if key.endswith("_hit_at_k")})
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=[*fieldnames, *extra])
        writer.writeheader()
        for row in rows:
            writer.writerow(row)


def main() -> None:
    parser = argparse.ArgumentParser(description="Compare rough retrieval variants on natural-question eval.")
    parser.add_argument("--cases", default=str(DEFAULT_CASES))
    parser.add_argument("--domain-config-dir", default=str(DEFAULT_DOMAIN_CONFIG_DIR))
    parser.add_argument("--knowledge-variant", default="v1", choices=["v1", "semantic_v2_clean"])
    parser.add_argument("--sentence-transformer-model", default=str(REPO_ROOT / "models" / "bge-small-zh-v1.5"))
    parser.add_argument("--dense-index-backend", default="none", choices=["none", "faiss"])
    parser.add_argument("--query-expansion-mode", default="adaptive", choices=["none", "routing-only", "retrieval-only", "adaptive", "full"])
    parser.add_argument("--query-rewrite-backend", default="rules", choices=["none", "rules"])
    parser.add_argument("--top-k", type=int, default=20)
    parser.add_argument("--variants", nargs="*", default=list(VARIANT_CONFIGS), choices=list(VARIANT_CONFIGS))
    parser.add_argument("--output-dir", default=str(DEFAULT_OUTPUT_DIR))
    args = parser.parse_args()

    cases = load_jsonl(Path(args.cases))
    specs = load_domain_specs(Path(args.domain_config_dir), knowledge_variant=args.knowledge_variant)
    output_dir = Path(args.output_dir)
    comparison_rows: list[dict[str, float | str]] = []
    for variant in args.variants:
        config = VARIANT_CONFIGS[variant]
        predictions = run_cases(
            cases,
            specs,
            embedding_backend=str(config["embedding_backend"]),
            sentence_transformer_model=args.sentence_transformer_model,
            retrieval_variant=config["retrieval_variant"],
            dense_index_backend=args.dense_index_backend,
            query_expansion_mode=args.query_expansion_mode,
            query_rewrite_backend=args.query_rewrite_backend,
            default_top_k=args.top_k,
            rerank_backend="none",
            cross_encoder_model=str(REPO_ROOT / "models" / "bge-reranker-base"),
            cross_encoder_batch_size=8,
            cross_encoder_top_n=10,
            cross_encoder_fusion_weight=0.6,
        )
        details, metrics = compute_metrics(cases, predictions, top_k=args.top_k)
        write_jsonl(output_dir / f"{variant}_predictions.jsonl", predictions)
        write_jsonl(output_dir / f"{variant}_details.jsonl", details)
        comparison_rows.append({"variant": variant, **metrics})

    comparison_path = output_dir / "comparison.csv"
    write_comparison_csv(comparison_path, comparison_rows)
    print("Retrieval ablation finished.")
    print(comparison_path)
    for row in comparison_rows:
        print(
            f"{row['variant']}: "
            f"hit@1={float(row['natural_answerable_hit_at_1']):.4f}, "
            f"hit@k={float(row['natural_answerable_hit_at_k']):.4f}, "
            f"mrr={float(row['natural_mrr']):.4f}"
        )


if __name__ == "__main__":
    main()
