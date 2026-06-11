from __future__ import annotations

import argparse
import csv
from pathlib import Path

from src.eval.retrieval_semantic_eval_runner import (
    DEFAULT_CASES,
    _apply_knowledge_overrides,
    compute_metrics,
    load_jsonl,
    run_cases,
    write_jsonl,
)
from src.runtime.config_loader import DEFAULT_DOMAIN_CONFIG_DIR, REPO_ROOT, load_domain_specs


DEFAULT_OUTPUT_DIR = REPO_ROOT / "reports" / "rerank_ablation"


def write_comparison_csv(path: Path, rows: list[dict[str, float | str]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fieldnames = [
        "variant",
        "case_count",
        "semantic_hit_at_1",
        "semantic_hit_at_k",
        "mean_reciprocal_rank",
        "doc_title_hit_at_k",
        "section_hit_at_k",
        "span_hit_at_k",
        "keywords_all_hit_at_k",
        "keywords_any_hit_at_k",
    ]
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        for row in rows:
            writer.writerow(row)


def main() -> None:
    parser = argparse.ArgumentParser(description="Compare retrieval rerank variants on semantic anchors.")
    parser.add_argument("--cases", default=str(DEFAULT_CASES))
    parser.add_argument("--domain-config-dir", default=str(DEFAULT_DOMAIN_CONFIG_DIR))
    parser.add_argument(
        "--knowledge-path",
        action="append",
        default=[],
        help="Override knowledge path as domain=path. Can be repeated.",
    )
    parser.add_argument("--embedding-backend", default="hybrid", choices=["auto", "tfidf", "sentence-transformers", "hybrid"])
    parser.add_argument("--sentence-transformer-model", default=str(REPO_ROOT / "models" / "bge-small-zh-v1.5"))
    parser.add_argument("--query-expansion-mode", default="adaptive", choices=["none", "routing-only", "retrieval-only", "adaptive", "full"])
    parser.add_argument("--top-k", type=int, default=20)
    parser.add_argument(
        "--variants",
        nargs="*",
        default=["none", "lexical", "cross-encoder", "cross_encoder_top10", "cross_encoder_fused"],
        choices=["none", "lexical", "cross-encoder", "cross_encoder_raw", "cross_encoder_top10", "cross_encoder_fused"],
    )
    parser.add_argument("--cross-encoder-model", default=str(REPO_ROOT / "models" / "bge-reranker-base"))
    parser.add_argument("--cross-encoder-batch-size", type=int, default=8)
    parser.add_argument("--cross-encoder-top-n", type=int, default=10)
    parser.add_argument("--cross-encoder-fusion-weight", type=float, default=0.6)
    parser.add_argument("--output-dir", default=str(DEFAULT_OUTPUT_DIR))
    args = parser.parse_args()

    cases = load_jsonl(Path(args.cases))
    specs = load_domain_specs(Path(args.domain_config_dir))
    specs = _apply_knowledge_overrides(specs, list(args.knowledge_path or []))
    output_dir = Path(args.output_dir)

    comparison_rows: list[dict[str, float | str]] = []
    for variant in args.variants:
        predictions = run_cases(
            cases,
            specs,
            embedding_backend=args.embedding_backend,
            sentence_transformer_model=args.sentence_transformer_model,
            query_expansion_mode=args.query_expansion_mode,
            default_top_k=args.top_k,
            rerank_backend=variant,
            cross_encoder_model=args.cross_encoder_model,
            cross_encoder_batch_size=args.cross_encoder_batch_size,
            cross_encoder_top_n=args.cross_encoder_top_n,
            cross_encoder_fusion_weight=args.cross_encoder_fusion_weight,
        )
        details, metrics = compute_metrics(cases, predictions)
        write_jsonl(output_dir / f"{variant}_predictions.jsonl", predictions)
        write_jsonl(output_dir / f"{variant}_details.jsonl", details)
        comparison_rows.append({"variant": variant, **metrics})

    comparison_path = output_dir / "comparison.csv"
    write_comparison_csv(comparison_path, comparison_rows)
    print("Rerank ablation finished.")
    print(comparison_path)
    for row in comparison_rows:
        print(
            f"{row['variant']}: "
            f"hit@1={float(row['semantic_hit_at_1']):.4f}, "
            f"hit@k={float(row['semantic_hit_at_k']):.4f}, "
            f"mrr={float(row['mean_reciprocal_rank']):.4f}"
        )


if __name__ == "__main__":
    main()
