from __future__ import annotations

import argparse
import csv
import json
from dataclasses import replace
from pathlib import Path
from typing import Any

from src.rag.embeddings import build_embedder
from src.rag.reranker import build_reranker
from src.rag.retriever import DomainRetriever
from src.runtime.config_loader import DEFAULT_DOMAIN_CONFIG_DIR, REPO_ROOT, load_domain_specs
from src.runtime.query_expansion import expand_query_for_domain, uses_retrieval_expansion_for_query
from src.runtime.types import AgentRequest, DomainSpec, RetrievalHit


DEFAULT_CASES = REPO_ROOT / "data" / "eval" / "retrieval_semantic_v2_eval.jsonl"
DEFAULT_OUTPUT_PATH = REPO_ROOT / "reports" / "retrieval_semantic_v2_predictions.jsonl"
DEFAULT_METRICS_PATH = REPO_ROOT / "reports" / "retrieval_semantic_v2_report.csv"
DEFAULT_DETAILS_PATH = REPO_ROOT / "reports" / "retrieval_semantic_v2_details.jsonl"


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
            handle.write(json.dumps(row, ensure_ascii=False) + "\n")


def write_metrics_csv(path: Path, metrics: dict[str, float]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(["metric", "value"])
        for key, value in metrics.items():
            writer.writerow([key, f"{value:.4f}"])


def _contains_any(text: str, needles: list[str]) -> bool:
    if not needles:
        return True
    lowered = text.lower()
    return any(needle.lower() in lowered for needle in needles)


def _contains_all(text: str, needles: list[str]) -> bool:
    if not needles:
        return True
    lowered = text.lower()
    return all(needle.lower() in lowered for needle in needles)


def _span_hit(actual: list[str], expected_any: list[str]) -> bool:
    if not expected_any:
        return True
    return bool(set(str(item) for item in actual) & set(str(item) for item in expected_any))


def _load_raw_rows(paths: tuple[Path, ...]) -> dict[str, dict[str, Any]]:
    rows: dict[str, dict[str, Any]] = {}
    for path in paths:
        for row in load_jsonl(path):
            rows[str(row["chunk_id"])] = row
    return rows


def _apply_knowledge_overrides(
    specs: dict[str, DomainSpec],
    overrides: list[str],
) -> dict[str, DomainSpec]:
    next_specs = dict(specs)
    for item in overrides:
        if "=" not in item:
            raise ValueError(f"--knowledge-path must use domain=path, got: {item}")
        domain, path_text = item.split("=", 1)
        domain = domain.strip()
        if domain not in next_specs:
            raise ValueError(f"Unknown domain in --knowledge-path: {domain}")
        path = Path(path_text).resolve()
        next_specs[domain] = replace(next_specs[domain], knowledge_source_paths=(path,))
    return next_specs


def _hit_payload(hit: RetrievalHit, raw_row: dict[str, Any]) -> dict[str, Any]:
    return {
        "chunk_id": hit.chunk_id,
        "score": round(hit.score, 4),
        "raw_score": round(hit.evidence_score, 4),
        "title": hit.title,
        "section": str(raw_row.get("section", "")),
        "source": hit.source,
        "span_ids": list(raw_row.get("span_ids", []) or []),
        "content": hit.content,
        "token_count_estimate": raw_row.get("token_count_estimate", ""),
    }


def hit_matches(case: dict[str, Any], hit: dict[str, Any]) -> dict[str, bool]:
    title = str(hit.get("title", ""))
    section = str(hit.get("section", ""))
    content_text = " ".join(
        str(hit.get(field, "") or "")
        for field in ("title", "section", "source", "content")
    )
    return {
        "doc_title": _contains_any(
            title,
            list(case.get("expected_doc_title_contains_any", []) or []),
        ),
        "section": _contains_any(
            section,
            list(case.get("expected_section_contains_any", []) or []),
        ),
        "span_ids": _span_hit(
            list(hit.get("span_ids", []) or []),
            list(case.get("expected_span_ids_any", []) or []),
        ),
        "keywords_all": _contains_all(
            content_text,
            list(case.get("expected_keywords_all", []) or []),
        ),
        "keywords_any": _contains_any(
            content_text,
            list(case.get("expected_keywords_any", []) or []),
        ),
    }


def _first_matching_rank(case: dict[str, Any], hits: list[dict[str, Any]]) -> tuple[int | None, dict[str, bool]]:
    aggregate = {
        "doc_title": False,
        "section": False,
        "span_ids": False,
        "keywords_all": False,
        "keywords_any": False,
    }
    for index, hit in enumerate(hits, start=1):
        checks = hit_matches(case, hit)
        aggregate = {key: aggregate[key] or checks[key] for key in aggregate}
        if all(checks.values()):
            return index, aggregate
    return None, aggregate


def run_cases(
    cases: list[dict[str, Any]],
    specs: dict[str, DomainSpec],
    *,
    embedding_backend: str,
    sentence_transformer_model: str,
    query_expansion_mode: str,
    default_top_k: int,
    rerank_backend: str,
    cross_encoder_model: str,
    cross_encoder_batch_size: int,
    cross_encoder_top_n: int = 10,
    cross_encoder_fusion_weight: float = 0.6,
) -> list[dict[str, Any]]:
    retrievers: dict[str, DomainRetriever] = {}
    raw_by_domain = {
        domain: _load_raw_rows(spec.knowledge_source_paths)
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
            )
        return retrievers[domain]

    predictions: list[dict[str, Any]] = []
    for case in cases:
        domain = str(case["domain"])
        request = AgentRequest(
            query=str(case.get("query", "")),
            dialog_history=tuple(case.get("dialog_history", []) or []),
        )
        if uses_retrieval_expansion_for_query(
            query_expansion_mode,
            request.query,
            request.dialog_history,
        ):
            retrieval_query, expansion_rules = expand_query_for_domain(
                request.query,
                domain,
                request.dialog_history,
            )
        else:
            retrieval_query, expansion_rules = request.query, ()
        hits = retriever_for(domain).retrieve(
            retrieval_query,
            top_k=int(case.get("top_k", default_top_k) or default_top_k),
        )
        raw_rows = raw_by_domain[domain]
        top_hits = [
            _hit_payload(hit, raw_rows.get(hit.chunk_id, {}))
            for hit in hits
        ]
        predictions.append(
            {
                "id": case["id"],
                "domain": domain,
                "retrieval_query": retrieval_query,
                "query_expansions": [rule.label for rule in expansion_rules],
                "top_hits": top_hits,
                "score_distribution": {
                    "scores": [hit["score"] for hit in top_hits],
                    "raw_scores": [hit.get("raw_score", hit["score"]) for hit in top_hits],
                },
            }
        )
    return predictions


def compute_metrics(
    cases: list[dict[str, Any]],
    predictions: list[dict[str, Any]],
) -> tuple[list[dict[str, Any]], dict[str, float]]:
    prediction_index = {str(row["id"]): row for row in predictions}
    details: list[dict[str, Any]] = []
    semantic_at_1 = 0
    semantic_at_k = 0
    reciprocal_rank_total = 0.0
    aggregate_hits = {
        "doc_title": 0,
        "section": 0,
        "span_ids": 0,
        "keywords_all": 0,
        "keywords_any": 0,
    }

    for case in cases:
        pred = prediction_index.get(str(case["id"]), {})
        top_hits = list(pred.get("top_hits", []) or [])
        rank, aggregate = _first_matching_rank(case, top_hits)
        if rank == 1:
            semantic_at_1 += 1
        if rank is not None:
            semantic_at_k += 1
            reciprocal_rank_total += 1.0 / rank
        for key in aggregate_hits:
            if aggregate[key]:
                aggregate_hits[key] += 1
        details.append(
            {
                "id": case["id"],
                "domain": case.get("domain", ""),
                "semantic_match_rank": rank or "",
                "semantic_hit_at_1": rank == 1,
                "semantic_hit_at_k": rank is not None,
                "aggregate_anchor_hits": aggregate,
                "top_hit_chunk_id": top_hits[0].get("chunk_id", "") if top_hits else "",
                "top_hit_title": top_hits[0].get("title", "") if top_hits else "",
                "top_hit_section": top_hits[0].get("section", "") if top_hits else "",
            }
        )

    total = len(cases) if cases else 1
    metrics = {
        "case_count": float(len(cases)),
        "semantic_hit_at_1": semantic_at_1 / total,
        "semantic_hit_at_k": semantic_at_k / total,
        "mean_reciprocal_rank": reciprocal_rank_total / total,
        "doc_title_hit_at_k": aggregate_hits["doc_title"] / total,
        "section_hit_at_k": aggregate_hits["section"] / total,
        "span_hit_at_k": aggregate_hits["span_ids"] / total,
        "keywords_all_hit_at_k": aggregate_hits["keywords_all"] / total,
        "keywords_any_hit_at_k": aggregate_hits["keywords_any"] / total,
    }
    return details, metrics


def main() -> None:
    parser = argparse.ArgumentParser(description="Evaluate retrieval using semantic chunk anchors.")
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
    parser.add_argument("--rerank-backend", default="cross-encoder", choices=["none", "lexical", "cross-encoder"])
    parser.add_argument("--cross-encoder-model", default=str(REPO_ROOT / "models" / "bge-reranker-base"))
    parser.add_argument("--cross-encoder-batch-size", type=int, default=8)
    parser.add_argument("--cross-encoder-top-n", type=int, default=10)
    parser.add_argument("--cross-encoder-fusion-weight", type=float, default=0.6)
    parser.add_argument("--output-path", default=str(DEFAULT_OUTPUT_PATH))
    parser.add_argument("--metrics-out", default=str(DEFAULT_METRICS_PATH))
    parser.add_argument("--details-out", default=str(DEFAULT_DETAILS_PATH))
    args = parser.parse_args()

    cases = load_jsonl(Path(args.cases))
    specs = load_domain_specs(Path(args.domain_config_dir))
    specs = _apply_knowledge_overrides(specs, list(args.knowledge_path or []))
    predictions = run_cases(
        cases,
        specs,
        embedding_backend=args.embedding_backend,
        sentence_transformer_model=args.sentence_transformer_model,
        query_expansion_mode=args.query_expansion_mode,
        default_top_k=args.top_k,
        rerank_backend=args.rerank_backend,
        cross_encoder_model=args.cross_encoder_model,
        cross_encoder_batch_size=args.cross_encoder_batch_size,
        cross_encoder_top_n=args.cross_encoder_top_n,
        cross_encoder_fusion_weight=args.cross_encoder_fusion_weight,
    )
    details, metrics = compute_metrics(cases, predictions)
    write_jsonl(Path(args.output_path), predictions)
    write_jsonl(Path(args.details_out), details)
    write_metrics_csv(Path(args.metrics_out), metrics)

    print("Semantic retrieval evaluation finished.")
    for key, value in metrics.items():
        print(f"{key}: {value:.4f}")


if __name__ == "__main__":
    main()
