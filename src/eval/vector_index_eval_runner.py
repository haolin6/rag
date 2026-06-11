from __future__ import annotations

import argparse
import csv
import time
from pathlib import Path

from src.eval.retrieval_natural_question_eval_runner import (
    DEFAULT_CASES,
    compute_metrics,
    load_jsonl,
    run_cases,
    write_jsonl,
)
from src.runtime.config_loader import DEFAULT_DOMAIN_CONFIG_DIR, REPO_ROOT, load_domain_specs


DEFAULT_OUTPUT_DIR = REPO_ROOT / "reports" / "experiments" / "vector_index_ablation"


def write_comparison_csv(path: Path, rows: list[dict[str, float | str]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fieldnames = sorted({key for row in rows for key in row})
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        for row in rows:
            writer.writerow(row)


def main() -> None:
    parser = argparse.ArgumentParser(description="Compare in-memory dense retrieval with optional FAISS index.")
    parser.add_argument("--cases", default=str(DEFAULT_CASES))
    parser.add_argument("--domain-config-dir", default=str(DEFAULT_DOMAIN_CONFIG_DIR))
    parser.add_argument("--knowledge-variant", default="v1", choices=["v1", "semantic_v2_clean"])
    parser.add_argument("--sentence-transformer-model", default=str(REPO_ROOT / "models" / "bge-small-zh-v1.5"))
    parser.add_argument("--top-k", type=int, default=20)
    parser.add_argument("--output-dir", default=str(DEFAULT_OUTPUT_DIR))
    args = parser.parse_args()

    cases = load_jsonl(Path(args.cases))
    specs = load_domain_specs(Path(args.domain_config_dir), knowledge_variant=args.knowledge_variant)
    output_dir = Path(args.output_dir)
    comparison_rows: list[dict[str, float | str]] = []
    for backend in ("none", "faiss"):
        started = time.perf_counter()
        predictions = run_cases(
            cases,
            specs,
            embedding_backend="sentence-transformers",
            sentence_transformer_model=args.sentence_transformer_model,
            retrieval_variant=None,
            dense_index_backend=backend,
            query_expansion_mode="adaptive",
            query_rewrite_backend="rules",
            default_top_k=args.top_k,
            rerank_backend="none",
            cross_encoder_model=str(REPO_ROOT / "models" / "bge-reranker-base"),
            cross_encoder_batch_size=8,
            cross_encoder_top_n=10,
            cross_encoder_fusion_weight=0.6,
        )
        elapsed = time.perf_counter() - started
        details, metrics = compute_metrics(cases, predictions, top_k=args.top_k)
        write_jsonl(output_dir / f"{backend}_predictions.jsonl", predictions)
        write_jsonl(output_dir / f"{backend}_details.jsonl", details)
        comparison_rows.append({"dense_index_backend": backend, "elapsed_seconds": elapsed, **metrics})

    comparison_path = output_dir / "comparison.csv"
    write_comparison_csv(comparison_path, comparison_rows)
    print("Vector index ablation finished.")
    print(comparison_path)
    for row in comparison_rows:
        print(
            f"{row['dense_index_backend']}: "
            f"hit@k={float(row['natural_answerable_hit_at_k']):.4f}, "
            f"elapsed={float(row['elapsed_seconds']):.3f}s"
        )


if __name__ == "__main__":
    main()
