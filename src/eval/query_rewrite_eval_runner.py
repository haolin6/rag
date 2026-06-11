from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path
from typing import Any

from src.eval.retrieval_natural_question_eval_runner import (
    first_matching_rank,
    load_jsonl,
    write_jsonl,
)
from src.rag.embeddings import build_embedder
from src.rag.reranker import NoReranker
from src.rag.retriever import DomainRetriever
from src.runtime.config_loader import DEFAULT_DOMAIN_CONFIG_DIR, REPO_ROOT, load_domain_specs
from src.runtime.query_expansion import rewrite_query_for_domain
from src.runtime.types import AgentRequest, DomainSpec


DEFAULT_CASES = REPO_ROOT / "data" / "eval" / "query_rewrite_v1.jsonl"
DEFAULT_OUTPUT_PATH = REPO_ROOT / "reports" / "experiments" / "query_rewrite_v1_predictions.jsonl"
DEFAULT_METRICS_PATH = REPO_ROOT / "reports" / "experiments" / "query_rewrite_v1_report.csv"
DEFAULT_DETAILS_PATH = REPO_ROOT / "reports" / "experiments" / "query_rewrite_v1_details.jsonl"
DEFAULT_AUDIT_PATH = REPO_ROOT / "reports" / "experiments" / "query_rewrite_v1_generation_audit.json"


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


def _contains_none(text: str, needles: list[str]) -> bool:
    lowered = text.lower()
    return not any(str(needle).lower() in lowered for needle in needles)


def _load_raw_rows(spec: DomainSpec) -> dict[str, dict[str, Any]]:
    rows: dict[str, dict[str, Any]] = {}
    for path in spec.knowledge_source_paths:
        with path.open("r", encoding="utf-8") as handle:
            for line in handle:
                cleaned = line.strip()
                if cleaned:
                    row = json.loads(cleaned)
                    rows[str(row.get("chunk_id", row.get("sp_id", "")))] = row
    return rows


def _hit_payload(hit, raw_row: dict[str, Any]) -> dict[str, Any]:
    payload = hit.to_dict()
    payload["section"] = str(raw_row.get("section", ""))
    return payload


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
        "assistant_source_grounded_count": sum(1 for case in cases if case.get("generation_method") == "assistant_source_grounded"),
        "assistant_boundary_source_grounded_count": sum(1 for case in cases if case.get("generation_method") == "assistant_boundary_source_grounded"),
        "template_or_script_smoke_count": sum(1 for case in cases if case.get("generation_method") == "synthetic_smoke"),
        "missing_source_basis_count": sum(1 for case in cases if not str(case.get("source_basis", "")).strip()),
    }
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(audit, ensure_ascii=False, indent=2), encoding="utf-8")


def run_cases(
    cases: list[dict[str, Any]],
    specs: dict[str, DomainSpec],
    *,
    embedding_backend: str,
    sentence_transformer_model: str,
    query_expansion_mode: str,
    query_rewrite_backend: str,
    top_k: int,
) -> list[dict[str, Any]]:
    retrievers: dict[str, DomainRetriever] = {}
    raw_rows: dict[str, dict[str, dict[str, Any]]] = {}

    def retriever_for(domain: str) -> DomainRetriever:
        if domain not in retrievers:
            retrievers[domain] = DomainRetriever.from_spec(
                specs[domain],
                build_embedder(
                    backend=embedding_backend,
                    sentence_transformer_model=sentence_transformer_model,
                ),
                reranker=NoReranker(),
            )
            raw_rows[domain] = _load_raw_rows(specs[domain])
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
        retriever = retriever_for(domain)
        original_hits = retriever.retrieve(request.query, top_k=top_k)
        rewritten_hits = retriever.retrieve(rewrite_result.rewritten_query, top_k=top_k)
        domain_rows = raw_rows[domain]
        predictions.append(
            {
                "id": case["id"],
                "domain": domain,
                "query_rewrite": rewrite_result.to_dict(),
                "original_top_hits": [_hit_payload(hit, domain_rows.get(hit.chunk_id, {})) for hit in original_hits],
                "rewritten_top_hits": [_hit_payload(hit, domain_rows.get(hit.chunk_id, {})) for hit in rewritten_hits],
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
    text_pass = 0
    preserve_pass = 0
    forbidden_pass = 0
    retrieval_not_worse_pass = 0
    changed_count = 0

    for case in cases:
        pred = prediction_index[str(case["id"])]
        rewrite = pred["query_rewrite"]
        rewritten_query = str(rewrite["rewritten_query"])
        original_rank = first_matching_rank(case, list(pred.get("original_top_hits", []) or [])[:top_k])
        rewritten_rank = first_matching_rank(case, list(pred.get("rewritten_top_hits", []) or [])[:top_k])
        contains_any = _contains_any(rewritten_query, list(case.get("expected_rewrite_contains_any", []) or []))
        contains_all = _contains_all(rewritten_query, list(case.get("expected_rewrite_contains_all", []) or []))
        no_forbidden = _contains_none(rewritten_query, list(case.get("forbidden_rewrite_terms", []) or []))
        preserved = bool(rewrite.get("preserved_intent", False)) == bool(case.get("expected_preserve_intent", True))
        if original_rank is None and rewritten_rank is None:
            not_worse = True
        elif original_rank is None:
            not_worse = rewritten_rank is not None
        elif rewritten_rank is None:
            not_worse = False
        else:
            not_worse = True
        if not bool(case.get("expected_retrieval_hit_not_worse", True)):
            not_worse = True

        text_ok = contains_any and contains_all
        text_pass += int(text_ok)
        preserve_pass += int(preserved)
        forbidden_pass += int(no_forbidden)
        retrieval_not_worse_pass += int(not_worse)
        changed_count += int(bool(rewrite.get("rewrite_changed", False)))
        details.append(
            {
                "id": case["id"],
                "domain": case.get("domain", ""),
                "rewrite_changed": bool(rewrite.get("rewrite_changed", False)),
                "contains_expected_terms": text_ok,
                "no_forbidden_terms": no_forbidden,
                "preserved_intent": preserved,
                "original_match_rank": original_rank or "",
                "rewritten_match_rank": rewritten_rank or "",
                "rank_delta": (
                    rewritten_rank - original_rank
                    if original_rank is not None and rewritten_rank is not None
                    else ""
                ),
                "retrieval_hit_not_worse": not_worse,
                "failure_reason": "" if (text_ok and preserved and no_forbidden and not_worse) else "rewrite_eval_check_failed",
            }
        )

    total = len(cases) or 1
    metrics = {
        "case_count": float(len(cases)),
        "rewrite_changed_rate": changed_count / total,
        "expected_terms_pass_rate": text_pass / total,
        "preserve_intent_pass_rate": preserve_pass / total,
        "forbidden_terms_pass_rate": forbidden_pass / total,
        "retrieval_hit_not_worse_rate": retrieval_not_worse_pass / total,
        "overall_query_rewrite_pass_rate": sum(
            1
            for row in details
            if row["contains_expected_terms"]
            and row["no_forbidden_terms"]
            and row["preserved_intent"]
            and row["retrieval_hit_not_worse"]
        )
        / total,
    }
    return details, metrics


def main() -> None:
    parser = argparse.ArgumentParser(description="Evaluate the independent query rewrite node.")
    parser.add_argument("--cases", default=str(DEFAULT_CASES))
    parser.add_argument("--domain-config-dir", default=str(DEFAULT_DOMAIN_CONFIG_DIR))
    parser.add_argument("--knowledge-variant", default="v1", choices=["v1", "semantic_v2_clean"])
    parser.add_argument("--embedding-backend", default="hybrid", choices=["auto", "tfidf", "sentence-transformers", "hybrid"])
    parser.add_argument("--sentence-transformer-model", default=str(REPO_ROOT / "models" / "bge-small-zh-v1.5"))
    parser.add_argument("--query-expansion-mode", default="adaptive", choices=["none", "routing-only", "retrieval-only", "adaptive", "full"])
    parser.add_argument("--query-rewrite-backend", default="rules", choices=["none", "rules"])
    parser.add_argument("--top-k", type=int, default=20)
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
        query_expansion_mode=args.query_expansion_mode,
        query_rewrite_backend=args.query_rewrite_backend,
        top_k=args.top_k,
    )
    details, metrics = compute_metrics(cases, predictions, top_k=args.top_k)
    write_jsonl(Path(args.output_path), predictions)
    write_jsonl(Path(args.details_out), details)
    write_metrics_csv(Path(args.metrics_out), metrics)
    write_generation_audit(Path(args.generation_audit_out), cases)
    print("Query rewrite evaluation finished.")
    for key, value in metrics.items():
        print(f"{key}: {value:.4f}")


if __name__ == "__main__":
    main()
