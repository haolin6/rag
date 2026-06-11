from __future__ import annotations

import argparse
import csv
import json
from collections import defaultdict
from pathlib import Path
from typing import Any

from src.rag.embeddings import build_embedder
from src.rag.reranker import build_reranker
from src.rag.retriever import DomainRetriever
from src.runtime.config_loader import DEFAULT_DOMAIN_CONFIG_DIR, REPO_ROOT, load_domain_specs
from src.runtime.query_expansion import rewrite_query_for_domain
from src.runtime.types import AgentRequest, DomainSpec, RetrievalHit


DEFAULT_CASES = REPO_ROOT / "data" / "eval" / "retrieval_natural_question_v1.jsonl"
DEFAULT_OUTPUT_PATH = REPO_ROOT / "reports" / "experiments" / "retrieval_natural_question_v1_predictions.jsonl"
DEFAULT_METRICS_PATH = REPO_ROOT / "reports" / "experiments" / "retrieval_natural_question_v1_report.csv"
DEFAULT_DETAILS_PATH = REPO_ROOT / "reports" / "experiments" / "retrieval_natural_question_v1_details.jsonl"
DEFAULT_AUDIT_PATH = REPO_ROOT / "reports" / "experiments" / "retrieval_natural_question_v1_generation_audit.json"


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


def write_generation_audit(path: Path, cases: list[dict[str, Any]]) -> None:
    audit = {
        "case_count": len(cases),
        "assistant_source_grounded_count": 0,
        "assistant_boundary_source_grounded_count": 0,
        "template_or_script_smoke_count": 0,
        "manual_added_count": 0,
        "missing_source_basis_count": 0,
    }
    for case in cases:
        method = str(case.get("generation_method", ""))
        if method == "assistant_source_grounded":
            audit["assistant_source_grounded_count"] += 1
        elif method == "assistant_boundary_source_grounded":
            audit["assistant_boundary_source_grounded_count"] += 1
        elif method == "synthetic_smoke":
            audit["template_or_script_smoke_count"] += 1
        elif method:
            audit["manual_added_count"] += 1
        if not str(case.get("source_basis", "")).strip():
            audit["missing_source_basis_count"] += 1
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(audit, ensure_ascii=False, indent=2), encoding="utf-8")


def _contains_any(text: str, needles: list[str]) -> bool:
    if not needles:
        return True
    lowered = text.lower()
    return any(str(needle).lower() in lowered for needle in needles)


def _contains_all(text: str, needles: list[str]) -> bool:
    if not needles:
        return True
    lowered = text.lower()
    return all(str(needle).lower() in lowered for needle in needles)


def _load_raw_rows(paths: tuple[Path, ...]) -> dict[str, dict[str, Any]]:
    rows: dict[str, dict[str, Any]] = {}
    for path in paths:
        with path.open("r", encoding="utf-8") as handle:
            for line in handle:
                cleaned = line.strip()
                if cleaned:
                    row = json.loads(cleaned)
                    rows[str(row.get("chunk_id", row.get("sp_id", "")))] = row
    return rows


def _hit_payload(hit: RetrievalHit, raw_row: dict[str, Any]) -> dict[str, Any]:
    payload = hit.to_dict()
    payload["section"] = str(raw_row.get("section", ""))
    payload["span_ids"] = list(raw_row.get("span_ids", []) or [])
    return payload


def _hit_text(hit: dict[str, Any]) -> str:
    return " ".join(
        str(hit.get(field, "") or "")
        for field in ("chunk_id", "title", "section", "source", "content", "tags")
    )


def natural_hit_matches(case: dict[str, Any], hit: dict[str, Any]) -> bool:
    expectation_fields = (
        case.get("acceptable_doc_title_contains_any"),
        case.get("acceptable_section_contains_any"),
        case.get("required_answer_keywords_any"),
        case.get("required_answer_keywords_all"),
    )
    if not any(expectation_fields):
        return False
    title = str(hit.get("title", ""))
    section = str(hit.get("section", ""))
    text = _hit_text(hit)
    return (
        _contains_any(title, list(case.get("acceptable_doc_title_contains_any", []) or []))
        and _contains_any(section, list(case.get("acceptable_section_contains_any", []) or []))
        and _contains_any(text, list(case.get("required_answer_keywords_any", []) or []))
        and _contains_all(text, list(case.get("required_answer_keywords_all", []) or []))
    )


def first_matching_rank(case: dict[str, Any], hits: list[dict[str, Any]]) -> int | None:
    for index, hit in enumerate(hits, start=1):
        if natural_hit_matches(case, hit):
            return index
    return None


def run_cases(
    cases: list[dict[str, Any]],
    specs: dict[str, DomainSpec],
    *,
    embedding_backend: str,
    sentence_transformer_model: str,
    retrieval_variant: str | None,
    dense_index_backend: str,
    query_expansion_mode: str,
    query_rewrite_backend: str,
    default_top_k: int,
    rerank_backend: str,
    cross_encoder_model: str,
    cross_encoder_batch_size: int,
    cross_encoder_top_n: int,
    cross_encoder_fusion_weight: float,
) -> list[dict[str, Any]]:
    retrievers: dict[str, DomainRetriever] = {}
    raw_by_domain = {domain: _load_raw_rows(spec.knowledge_source_paths) for domain, spec in specs.items()}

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
        request = AgentRequest(
            query=str(case.get("query", "")),
            dialog_history=tuple(case.get("dialog_history", []) or []),
        )
        rewrite_result = rewrite_query_for_domain(
            request.query,
            domain,
            request.dialog_history,
            rewrite_backend=query_rewrite_backend,
            expansion_mode=query_expansion_mode,
        )
        hits = retriever_for(domain).retrieve(
            rewrite_result.rewritten_query,
            top_k=int(case.get("top_k", default_top_k) or default_top_k),
        )
        raw_rows = raw_by_domain[domain]
        top_hits = [_hit_payload(hit, raw_rows.get(hit.chunk_id, {})) for hit in hits]
        predictions.append(
            {
                "id": case["id"],
                "domain": domain,
                "original_query": request.query,
                "retrieval_query": rewrite_result.rewritten_query,
                "query_rewrite": rewrite_result.to_dict(),
                "top_hits": top_hits,
                "score_distribution": {
                    "scores": [round(hit.score, 4) for hit in hits],
                    "raw_scores": [round(hit.evidence_score, 4) for hit in hits],
                },
            }
        )
    return predictions


def compute_metrics(
    cases: list[dict[str, Any]],
    predictions: list[dict[str, Any]],
    *,
    top_k: int,
) -> tuple[list[dict[str, Any]], dict[str, float]]:
    prediction_index = {str(row["id"]): row for row in predictions}
    details: list[dict[str, Any]] = []
    answerable_count = 0
    hit_at_1 = 0
    hit_at_k = 0
    reciprocal_rank_total = 0.0
    boundary_count = 0
    boundary_without_match = 0
    by_domain: dict[str, dict[str, float]] = defaultdict(lambda: {"count": 0.0, "hit_at_k": 0.0})

    for case in cases:
        prediction = prediction_index.get(str(case["id"]), {})
        top_hits = list(prediction.get("top_hits", []) or [])[:top_k]
        rank = first_matching_rank(case, top_hits)
        should_retrieve = bool(case.get("expected_should_retrieve", True))
        domain = str(case.get("domain", ""))

        if should_retrieve:
            answerable_count += 1
            by_domain[domain]["count"] += 1.0
            if rank == 1:
                hit_at_1 += 1
            if rank is not None:
                hit_at_k += 1
                reciprocal_rank_total += 1.0 / rank
                by_domain[domain]["hit_at_k"] += 1.0
        else:
            boundary_count += 1
            if rank is None:
                boundary_without_match += 1

        details.append(
            {
                "id": case["id"],
                "domain": domain,
                "case_category": case.get("case_category", ""),
                "expected_should_retrieve": should_retrieve,
                "natural_match_rank": rank or "",
                "natural_hit_at_1": rank == 1,
                "natural_hit_at_k": rank is not None,
                "top_hit_chunk_id": top_hits[0].get("chunk_id", "") if top_hits else "",
                "top_hit_title": top_hits[0].get("title", "") if top_hits else "",
                "failure_reason": "" if (rank is not None or not should_retrieve) else "no_acceptable_evidence_in_top_k",
            }
        )

    denominator = answerable_count if answerable_count else 1
    metrics: dict[str, float] = {
        "case_count": float(len(cases)),
        "answerable_case_count": float(answerable_count),
        "boundary_case_count": float(boundary_count),
        "natural_answerable_hit_at_1": hit_at_1 / denominator,
        "natural_answerable_hit_at_k": hit_at_k / denominator,
        "natural_mrr": reciprocal_rank_total / denominator,
        "boundary_no_acceptable_hit_rate": boundary_without_match / (boundary_count or 1),
    }
    for domain, row in sorted(by_domain.items()):
        metrics[f"{domain}_hit_at_k"] = row["hit_at_k"] / (row["count"] or 1.0)
    return details, metrics


def main() -> None:
    parser = argparse.ArgumentParser(description="Evaluate retrieval on source-checked natural user questions.")
    parser.add_argument("--cases", default=str(DEFAULT_CASES))
    parser.add_argument("--domain-config-dir", default=str(DEFAULT_DOMAIN_CONFIG_DIR))
    parser.add_argument("--knowledge-variant", default="v1", choices=["v1", "semantic_v2_clean"])
    parser.add_argument("--embedding-backend", default="hybrid", choices=["auto", "tfidf", "sentence-transformers", "hybrid"])
    parser.add_argument("--retrieval-variant", default="", choices=["", "bm25_only", "dense_only", "hybrid_rrf"])
    parser.add_argument("--sentence-transformer-model", default=str(REPO_ROOT / "models" / "bge-small-zh-v1.5"))
    parser.add_argument("--dense-index-backend", default="none", choices=["none", "faiss"])
    parser.add_argument("--query-expansion-mode", default="adaptive", choices=["none", "routing-only", "retrieval-only", "adaptive", "full"])
    parser.add_argument("--query-rewrite-backend", default="rules", choices=["none", "rules"])
    parser.add_argument("--top-k", type=int, default=20)
    parser.add_argument("--rerank-backend", default="none", choices=["none", "lexical", "cross-encoder", "cross_encoder_raw", "cross_encoder_top10", "cross_encoder_fused"])
    parser.add_argument("--cross-encoder-model", default=str(REPO_ROOT / "models" / "bge-reranker-base"))
    parser.add_argument("--cross-encoder-batch-size", type=int, default=8)
    parser.add_argument("--cross-encoder-top-n", type=int, default=10)
    parser.add_argument("--cross-encoder-fusion-weight", type=float, default=0.6)
    parser.add_argument("--output-path", default=str(DEFAULT_OUTPUT_PATH))
    parser.add_argument("--metrics-out", default=str(DEFAULT_METRICS_PATH))
    parser.add_argument("--details-out", default=str(DEFAULT_DETAILS_PATH))
    parser.add_argument("--generation-audit-out", default=str(DEFAULT_AUDIT_PATH))
    args = parser.parse_args()

    cases = load_jsonl(Path(args.cases))
    specs = load_domain_specs(Path(args.domain_config_dir), knowledge_variant=args.knowledge_variant)
    predictions = run_cases(
        cases,
        specs,
        embedding_backend=args.embedding_backend,
        sentence_transformer_model=args.sentence_transformer_model,
        retrieval_variant=args.retrieval_variant or None,
        dense_index_backend=args.dense_index_backend,
        query_expansion_mode=args.query_expansion_mode,
        query_rewrite_backend=args.query_rewrite_backend,
        default_top_k=args.top_k,
        rerank_backend=args.rerank_backend,
        cross_encoder_model=args.cross_encoder_model,
        cross_encoder_batch_size=args.cross_encoder_batch_size,
        cross_encoder_top_n=args.cross_encoder_top_n,
        cross_encoder_fusion_weight=args.cross_encoder_fusion_weight,
    )
    details, metrics = compute_metrics(cases, predictions, top_k=args.top_k)
    write_jsonl(Path(args.output_path), predictions)
    write_jsonl(Path(args.details_out), details)
    write_metrics_csv(Path(args.metrics_out), metrics)
    write_generation_audit(Path(args.generation_audit_out), cases)

    print("Natural-question retrieval evaluation finished.")
    for key, value in metrics.items():
        print(f"{key}: {value:.4f}")


if __name__ == "__main__":
    main()
