from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path
from typing import Any

from src.eval.retrieval_natural_question_eval_runner import (
    DEFAULT_CASES,
    compute_metrics,
    load_jsonl,
    run_cases,
    write_jsonl,
)
from src.runtime.config_loader import DEFAULT_DOMAIN_CONFIG_DIR, REPO_ROOT, load_domain_specs


DEFAULT_OUTPUT_DIR = REPO_ROOT / "reports" / "experiments" / "chunk_variant_ablation"


def _chunk_quality_stats(specs) -> dict[str, float]:
    total = 0
    token_total = 0
    too_short = 0
    question_only = 0
    navigation_only = 0
    for spec in specs.values():
        for path in spec.knowledge_source_paths:
            with path.open("r", encoding="utf-8") as handle:
                for line in handle:
                    cleaned = line.strip()
                    if not cleaned:
                        continue
                    row = json.loads(cleaned)
                    content = str(row.get("content") or row.get("text_sp") or "")
                    token_count = int(row.get("token_count_estimate") or len(content.split()) or len(content))
                    total += 1
                    token_total += token_count
                    too_short += int(token_count < 8)
                    stripped = content.strip()
                    question_only += int(stripped.endswith("?") or stripped.endswith("？"))
                    navigation_only += int(stripped.isupper() and len(stripped) < 80)
    denominator = total or 1
    return {
        "chunk_count": float(total),
        "avg_chunk_token_count": token_total / denominator,
        "too_short_chunk_count": float(too_short),
        "question_only_chunk_count": float(question_only),
        "navigation_only_chunk_count": float(navigation_only),
    }


def write_comparison_csv(path: Path, rows: list[dict[str, float | str]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fieldnames = sorted({key for row in rows for key in row})
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        for row in rows:
            writer.writerow(row)


def main() -> None:
    parser = argparse.ArgumentParser(description="Compare knowledge chunk source variants.")
    parser.add_argument("--cases", default=str(DEFAULT_CASES))
    parser.add_argument("--domain-config-dir", default=str(DEFAULT_DOMAIN_CONFIG_DIR))
    parser.add_argument("--sentence-transformer-model", default=str(REPO_ROOT / "models" / "bge-small-zh-v1.5"))
    parser.add_argument("--top-k", type=int, default=20)
    parser.add_argument("--variants", nargs="*", default=["v1", "semantic_v2_clean"], choices=["v1", "semantic_v2_clean"])
    parser.add_argument("--output-dir", default=str(DEFAULT_OUTPUT_DIR))
    args = parser.parse_args()

    cases = load_jsonl(Path(args.cases))
    output_dir = Path(args.output_dir)
    comparison_rows: list[dict[str, float | str]] = []
    for variant in args.variants:
        specs = load_domain_specs(Path(args.domain_config_dir), knowledge_variant=variant)
        predictions = run_cases(
            cases,
            specs,
            embedding_backend="tfidf",
            sentence_transformer_model=args.sentence_transformer_model,
            retrieval_variant=None,
            dense_index_backend="none",
            query_expansion_mode="adaptive",
            query_rewrite_backend="rules",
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
        comparison_rows.append({"variant": variant, **metrics, **_chunk_quality_stats(specs)})

    comparison_path = output_dir / "comparison.csv"
    write_comparison_csv(comparison_path, comparison_rows)
    print("Chunk variant ablation finished.")
    print(comparison_path)
    for row in comparison_rows:
        print(
            f"{row['variant']}: "
            f"hit@k={float(row['natural_answerable_hit_at_k']):.4f}, "
            f"avg_tokens={float(row['avg_chunk_token_count']):.2f}"
        )


if __name__ == "__main__":
    main()
