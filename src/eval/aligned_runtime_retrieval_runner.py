from __future__ import annotations

import argparse
import csv
import json
import subprocess
from collections import Counter
from dataclasses import replace
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from src.eval.doc2dial_gold_utils import (
    compute_gold_metrics,
    first_doc_rank,
    first_span_rank,
    hit_payload,
    load_jsonl,
    load_raw_chunks,
)
from src.runtime.config_loader import REPO_ROOT, RuntimeConfig, load_runtime_config
from src.runtime.engine import RoutedAgentEngine
from src.runtime.retrieval_repair import GroundingConfig, RetrievalRepairConfig, run_retrieval_repair
from src.runtime.types import AgentRequest, DomainSpec, RetrievalHit


TRACK = "doc2dial_aligned_runtime"
DOMAIN_SET_ID = "doc2dial_aligned_v1"
CORPUS_SNAPSHOT_ID = "doc2dial_gold_chunks_section_small_v1"
DEFAULT_SENTENCE_TRANSFORMER_MODEL = REPO_ROOT / "models" / "bge-small-zh-v1.5"
VARIANT_CONFIGS = {
    "tfidf": {"embedding_backend": "tfidf", "retrieval_variant": ""},
    "bm25_only": {"embedding_backend": "tfidf", "retrieval_variant": "bm25_only"},
    "dense_only": {"embedding_backend": "hybrid", "retrieval_variant": "dense_only"},
    "hybrid_rrf": {"embedding_backend": "hybrid", "retrieval_variant": "hybrid_rrf"},
}


def repo_path(path: str | Path) -> Path:
    candidate = Path(path)
    return candidate if candidate.is_absolute() else REPO_ROOT / candidate


def _utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def _relative(path: Path) -> str:
    try:
        return str(path.resolve().relative_to(REPO_ROOT.resolve())).replace("\\", "/")
    except ValueError:
        return str(path)


def _git_sha() -> str:
    try:
        result = subprocess.run(
            ["git", "-c", f"safe.directory={REPO_ROOT}", "rev-parse", "HEAD"],
            cwd=REPO_ROOT,
            check=True,
            capture_output=True,
            text=True,
        )
    except Exception:
        return "not_available"
    return result.stdout.strip() or "not_available"


def write_jsonl(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as handle:
        for row in rows:
            handle.write(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n")


def write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True), encoding="utf-8")


def write_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if not rows:
        path.write_text("", encoding="utf-8")
        return
    preferred = [
        "table",
        "metric_name",
        "value",
        "metric_type",
        "gate_status",
        "owner_layer",
        "source_path",
        "notes",
    ]
    keys = sorted({key for row in rows for key in row})
    fieldnames = [key for key in preferred if key in keys]
    fieldnames.extend(key for key in keys if key not in set(fieldnames))
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def _load_engine(config: RuntimeConfig) -> RoutedAgentEngine:
    return RoutedAgentEngine.from_defaults(
        domain_config_dir=config.domain_config_dir,
        embedding_backend=config.embedding_backend,
        retrieval_variant=config.retrieval_variant or None,
        sentence_transformer_model=config.sentence_transformer_model,
        dense_index_backend=config.dense_index_backend,
        router_backend=config.router_backend,
        router_embedding_backend=config.router_embedding_backend or None,
        router_sentence_transformer_model=config.router_sentence_transformer_model or None,
        response_mode=config.response_mode,
        agent_backend=config.agent_backend,
        model_path=config.model_path if str(config.model_path) else None,
        local_model_max_new_tokens=config.local_model_max_new_tokens,
        cpu_only=config.cpu_only,
        router_confidence_threshold=config.router_confidence_threshold,
        query_expansion_mode=config.query_expansion_mode,
        query_rewrite_backend=config.query_rewrite_backend,
        knowledge_variant=config.knowledge_variant,
        rerank_backend=config.rerank_backend,
        cross_encoder_model=config.cross_encoder_model if str(config.cross_encoder_model) else None,
        cross_encoder_batch_size=config.cross_encoder_batch_size,
        cross_encoder_top_n=config.cross_encoder_top_n,
        cross_encoder_fusion_weight=config.cross_encoder_fusion_weight,
        retrieval_repair_config=RetrievalRepairConfig(
            enabled=config.retrieval_repair.enabled,
            max_retrieval_attempts=config.retrieval_repair.max_retrieval_attempts,
            query_sufficiency_backend=config.retrieval_repair.query_sufficiency_backend,
            history_resolution_backend=config.retrieval_repair.history_resolution_backend,
            contextualize_backend=config.retrieval_repair.contextualize_backend,
            rewrite_backend=config.retrieval_repair.rewrite_backend,
            evidence_check_backend=config.retrieval_repair.evidence_check_backend,
            write_attempt_trace=config.retrieval_repair.write_attempt_trace,
            accept_repair_score_delta=config.retrieval_repair.accept_repair_score_delta,
        ),
        grounding_config=GroundingConfig(
            claim_level_enabled=config.grounding.claim_level_enabled,
            mode=config.grounding.mode,
            claim_verifier_backend=config.grounding.claim_verifier_backend,
            claim_repair_backend=config.grounding.claim_repair_backend,
        ),
    )


def _case_id(case: dict[str, Any]) -> str:
    return str(case.get("id") or case.get("case_id") or "")


def _raw_chunks_by_domain(specs: dict[str, DomainSpec]) -> dict[str, dict[str, dict[str, Any]]]:
    return {domain: load_raw_chunks(spec.knowledge_source_paths) for domain, spec in specs.items()}


def _payload_hits(
    *,
    hits: list[RetrievalHit],
    raw_rows: dict[str, dict[str, Any]],
) -> list[dict[str, Any]]:
    return [hit_payload(hit, raw_rows.get(hit.chunk_id, {})) for hit in hits]


def _gold_chunk_covered(case: dict[str, Any], raw_rows: dict[str, dict[str, Any]]) -> bool:
    gold_spans = {str(item) for item in case.get("gold_spans", []) or []}
    doc_id = str(case.get("doc_id", ""))
    for row in raw_rows.values():
        if str(row.get("doc_id", "")) != doc_id:
            continue
        if gold_spans & {str(item) for item in row.get("span_ids", []) or []}:
            return True
    return False


def _retrieve_with_runtime_logic(
    *,
    engine: RoutedAgentEngine,
    config: RuntimeConfig,
    domain: str,
    query: str,
    dialog_history: tuple[str, ...],
) -> tuple[list[RetrievalHit], dict[str, Any]]:
    agent = engine.registry.get_agent(domain)
    result = run_retrieval_repair(
        query=query,
        dialog_history=dialog_history,
        domain=domain,
        retrieve=agent.retrieve_hits,
        min_retrieval_score=agent.spec.min_retrieval_score,
        query_expansion_mode=engine.query_expansion_mode,
        query_rewrite_backend=engine.query_rewrite_backend,
        config=config.retrieval_repair,
        retriever_backend=agent.retriever.embedder.backend_name,
        retriever_notes=agent.retriever_trace_notes(),
    )
    rewrite_payload = result.query_rewrite_result.to_dict() if result.query_rewrite_result else {}
    trace = {
        "retrieval_query": result.retrieval_query,
        "rewritten_query": result.rewritten_query or rewrite_payload.get("rewritten_query", result.retrieval_query),
        "rewrite_changed": bool(rewrite_payload.get("rewrite_changed", False)),
        "rewrite_backend": rewrite_payload.get("rewrite_backend", engine.query_rewrite_backend),
        "attempt_count": result.attempt_count,
        "latency_ms": sum(float(attempt.latency_ms) for attempt in result.attempts),
        "trace": list(result.trace),
    }
    return result.hits, trace


def _query_only_hits(
    *,
    engine: RoutedAgentEngine,
    domain: str,
    query: str,
) -> list[RetrievalHit]:
    return engine.registry.get_agent(domain).retrieve_hits(query)


def _rank_or_empty(value: int | None) -> int | str:
    return value if value is not None else ""


def _classify_failure(
    *,
    gold_chunk_covered: bool,
    route_correct: bool,
    oracle_hit_at_20: bool,
    routed_hit_at_20: bool,
    query_only_rank: int | None,
    rewrite_rank: int | None,
) -> tuple[str, list[str], list[str], str]:
    if routed_hit_at_20:
        return "none", [], [], ""
    if not gold_chunk_covered:
        return "chunk_index", ["chunk_index"], ["gold_chunk_not_covered"], "Gold span is absent from indexed chunks."
    if not route_correct:
        return "router", ["router"], ["wrong_route"], "Route error is upstream, so miss is not attributed to retriever."
    if not oracle_hit_at_20:
        return "retriever", ["retriever"], ["oracle_retrieval_miss"], "Even oracle-domain retrieval missed the gold span."
    rewrite_hurts = query_only_rank is not None and (rewrite_rank is None or rewrite_rank > query_only_rank)
    if rewrite_hurts:
        return "query_rewrite", ["query_rewrite", "retriever"], ["rewrite_harm"], "Rewrite made gold rank worse."
    return "retriever", ["retriever"], ["runtime_retrieval_miss"], "Route is correct and oracle can hit, but routed retrieval missed."


def run_cases(
    *,
    cases: list[dict[str, Any]],
    engine: RoutedAgentEngine,
    config: RuntimeConfig,
    top_k: int,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]]]:
    raw_by_domain = _raw_chunks_by_domain(engine.registry._specs)  # noqa: SLF001 - eval runner needs loaded specs.
    predictions: list[dict[str, Any]] = []
    details: list[dict[str, Any]] = []
    attribution: list[dict[str, Any]] = []

    for case in cases:
        case_id = _case_id(case)
        gold_domain = str(case["domain"])
        query = str(case.get("query", ""))
        dialog_history = tuple(str(item) for item in case.get("dialog_history", []) or [])
        request = AgentRequest(query=query, dialog_history=dialog_history)
        route = engine.route(request)
        predicted_domain = route.domain if route.confidence >= engine.router_confidence_threshold else ""
        route_correct = predicted_domain == gold_domain

        gold_raw_rows = raw_by_domain[gold_domain]
        oracle_hits, oracle_trace = _retrieve_with_runtime_logic(
            engine=engine,
            config=config,
            domain=gold_domain,
            query=query,
            dialog_history=dialog_history,
        )
        oracle_payload = _payload_hits(hits=oracle_hits, raw_rows=gold_raw_rows)
        oracle_span_rank = first_span_rank(case, oracle_payload, top_k=top_k)
        oracle_doc_rank = first_doc_rank(case, oracle_payload, top_k=top_k)
        if oracle_trace.get("rewrite_changed"):
            query_only_payload = _payload_hits(
                hits=_query_only_hits(engine=engine, domain=gold_domain, query=query),
                raw_rows=gold_raw_rows,
            )
            query_only_rank = first_span_rank(case, query_only_payload, top_k=top_k)
        else:
            query_only_rank = oracle_span_rank

        routed_payload: list[dict[str, Any]] = []
        routed_trace: dict[str, Any] = {
            "retrieval_query": "",
            "rewritten_query": "",
            "rewrite_changed": False,
            "rewrite_backend": engine.query_rewrite_backend,
            "attempt_count": 0,
            "latency_ms": 0.0,
            "trace": [],
        }
        if predicted_domain == gold_domain:
            routed_payload = oracle_payload
            routed_trace = oracle_trace
        elif predicted_domain:
            routed_hits, routed_trace = _retrieve_with_runtime_logic(
                engine=engine,
                config=config,
                domain=predicted_domain,
                query=query,
                dialog_history=dialog_history,
            )
            routed_payload = _payload_hits(hits=routed_hits, raw_rows=raw_by_domain[predicted_domain])
        routed_span_rank = first_span_rank(case, routed_payload, top_k=top_k)
        routed_doc_rank = first_doc_rank(case, routed_payload, top_k=top_k)

        gold_chunk_covered = _gold_chunk_covered(case, gold_raw_rows)
        primary_layer, contributing_layers, failure_tags, notes = _classify_failure(
            gold_chunk_covered=gold_chunk_covered,
            route_correct=route_correct,
            oracle_hit_at_20=oracle_span_rank is not None and oracle_span_rank <= top_k,
            routed_hit_at_20=routed_span_rank is not None and routed_span_rank <= top_k,
            query_only_rank=query_only_rank,
            rewrite_rank=oracle_span_rank,
        )
        rewrite_gain_or_harm = "neutral"
        if query_only_rank is None and oracle_span_rank is not None:
            rewrite_gain_or_harm = "gain"
        elif query_only_rank is not None and oracle_span_rank is None:
            rewrite_gain_or_harm = "harm"
        elif query_only_rank is not None and oracle_span_rank is not None:
            if oracle_span_rank < query_only_rank:
                rewrite_gain_or_harm = "gain"
            elif oracle_span_rank > query_only_rank:
                rewrite_gain_or_harm = "harm"

        prediction = {
            "schema_version": "eval_prediction_v1",
            "case_id": case_id,
            "id": case_id,
            "gold_domain": gold_domain,
            "gold_doc_id": case.get("doc_id", ""),
            "gold_span_ids": list(case.get("gold_spans", []) or []),
            "router": {
                "predicted_domain": predicted_domain,
                "raw_predicted_domain": route.domain,
                "confidence": route.confidence,
                "top2_domains": list(route.top2_domains),
                "reason": route.reason,
                "raw_scores": route.raw_scores,
            },
            "retrieval": {
                "oracle_domain": gold_domain,
                "oracle_query": oracle_trace.get("retrieval_query", query),
                "routed_domain": predicted_domain,
                "routed_query": routed_trace.get("retrieval_query", ""),
                "top_hits": routed_payload[:top_k],
                "oracle_top_hits": oracle_payload[:top_k],
            },
            "trace": {
                "oracle": oracle_trace,
                "routed": routed_trace,
            },
        }
        detail = {
            "case_id": case_id,
            "gold_domain": gold_domain,
            "predicted_domain": predicted_domain,
            "route_correct": route_correct,
            "router_confidence": round(route.confidence, 6),
            "original_query": query,
            "rewrite_query": routed_trace.get("retrieval_query", ""),
            "used_tool": "retrieve_knowledge" if predicted_domain else "fallback",
            "oracle_span_rank": _rank_or_empty(oracle_span_rank),
            "oracle_doc_rank": _rank_or_empty(oracle_doc_rank),
            "routed_span_rank": _rank_or_empty(routed_span_rank),
            "routed_doc_rank": _rank_or_empty(routed_doc_rank),
            "routed_hit_at_1": routed_span_rank == 1,
            "routed_hit_at_20": routed_span_rank is not None and routed_span_rank <= top_k,
            "oracle_hit_at_20": oracle_span_rank is not None and oracle_span_rank <= top_k,
            "latency_ms": round(float(routed_trace.get("latency_ms", 0.0) or 0.0), 4),
            "trace_ref": case_id,
        }
        failure = {
            "case_id": case_id,
            "gold_domain": gold_domain,
            "predicted_domain": predicted_domain,
            "route_correct": route_correct,
            "oracle_domain_hit_at_20": oracle_span_rank is not None and oracle_span_rank <= top_k,
            "routed_hit_at_20": routed_span_rank is not None and routed_span_rank <= top_k,
            "oracle_span_rank": _rank_or_empty(oracle_span_rank),
            "routed_span_rank": _rank_or_empty(routed_span_rank),
            "query_only_span_rank": _rank_or_empty(query_only_rank),
            "rewrite_span_rank": _rank_or_empty(oracle_span_rank),
            "rewrite_gain_or_harm": rewrite_gain_or_harm,
            "gold_chunk_covered": gold_chunk_covered,
            "primary_failure_layer": primary_layer,
            "contributing_failure_layers": contributing_layers,
            "failure_tags": failure_tags,
            "notes": notes,
        }
        predictions.append(prediction)
        details.append(detail)
        attribution.append(failure)
    return predictions, details, attribution


def _rate(rows: list[dict[str, Any]], predicate) -> float:
    return sum(1 for row in rows if predicate(row)) / (len(rows) or 1)


def _rank_metric_rows(metrics: dict[str, float], *, table: str, source_path: Path) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for key, value in sorted(metrics.items()):
        if key.endswith(".case_count") or key == "case_count":
            metric_type = "diagnostic"
        elif key in {"span_hit_at_20", "span_hit_at_1", "doc_hit_at_20", "span_mrr"}:
            metric_type = "gate" if key == "span_hit_at_20" else "diagnostic"
        else:
            metric_type = "diagnostic"
        rows.append(
            {
                "table": table,
                "metric_name": key,
                "value": round(float(value), 6),
                "metric_type": metric_type,
                "gate_status": "not_configured",
                "owner_layer": "retrieval",
                "source_path": _relative(source_path),
                "notes": "",
            }
        )
    return rows


def _conditional_metric_rows(
    *,
    details: list[dict[str, Any]],
    attribution: list[dict[str, Any]],
    oracle_metrics: dict[str, float],
    details_path: Path,
    attribution_path: Path,
) -> list[dict[str, Any]]:
    route_correct_rows = [row for row in details if row["route_correct"]]
    layer_counts = Counter(str(row["primary_failure_layer"]) for row in attribution)
    rows = [
        {
            "table": "routed_runtime_retrieval",
            "metric_name": "aligned_runtime_span_hit_at_20",
            "value": round(_rate(details, lambda row: bool(row["routed_hit_at_20"])), 6),
            "metric_type": "gate",
            "gate_status": "not_configured",
            "owner_layer": "retrieval",
            "source_path": _relative(details_path),
            "notes": "Routed runtime hit rate from query -> router -> retrieve.",
        },
        {
            "table": "routed_runtime_retrieval",
            "metric_name": "route_accuracy",
            "value": round(_rate(details, lambda row: bool(row["route_correct"])), 6),
            "metric_type": "gate",
            "gate_status": "not_configured",
            "owner_layer": "router",
            "source_path": _relative(details_path),
            "notes": "Gold domain equals routed domain after confidence threshold.",
        },
        {
            "table": "routed_runtime_retrieval",
            "metric_name": "span_hit_at_20_given_route_correct",
            "value": round(_rate(route_correct_rows, lambda row: bool(row["routed_hit_at_20"])), 6),
            "metric_type": "diagnostic",
            "gate_status": "not_configured",
            "owner_layer": "retrieval",
            "source_path": _relative(details_path),
            "notes": "Retrieval quality conditional on correct routing.",
        },
        {
            "table": "oracle_retrieval",
            "metric_name": "oracle_span_hit_at_20",
            "value": round(float(oracle_metrics.get("span_hit_at_20", 0.0)), 6),
            "metric_type": "gate",
            "gate_status": "not_configured",
            "owner_layer": "retrieval",
            "source_path": _relative(details_path),
            "notes": "Oracle-domain retrieval upper bound.",
        },
        {
            "table": "routed_runtime_retrieval",
            "metric_name": "routed_minus_oracle_gap",
            "value": round(
                float(oracle_metrics.get("span_hit_at_20", 0.0))
                - _rate(details, lambda row: bool(row["routed_hit_at_20"])),
                6,
            ),
            "metric_type": "diagnostic",
            "gate_status": "not_configured",
            "owner_layer": "retrieval",
            "source_path": _relative(details_path),
            "notes": "Oracle upper bound minus routed runtime hit rate.",
        },
        {
            "table": "failure_attribution",
            "metric_name": "rewrite_harm_rate",
            "value": round(_rate(attribution, lambda row: row["rewrite_gain_or_harm"] == "harm"), 6),
            "metric_type": "diagnostic",
            "gate_status": "not_configured",
            "owner_layer": "query_rewrite",
            "source_path": _relative(attribution_path),
            "notes": "",
        },
        {
            "table": "failure_attribution",
            "metric_name": "gold_chunk_coverage_rate",
            "value": round(_rate(attribution, lambda row: bool(row["gold_chunk_covered"])), 6),
            "metric_type": "gate",
            "gate_status": "not_configured",
            "owner_layer": "chunk_index",
            "source_path": _relative(attribution_path),
            "notes": "",
        },
    ]
    denominator = len(attribution) or 1
    for layer, count in sorted(layer_counts.items()):
        rows.append(
            {
                "table": "failure_attribution",
                "metric_name": f"primary_failure_layer.{layer}_rate",
                "value": round(count / denominator, 6),
                "metric_type": "diagnostic",
                "gate_status": "not_configured",
                "owner_layer": layer if layer != "none" else "retrieval",
                "source_path": _relative(attribution_path),
                "notes": "",
            }
        )
    return rows


def _score_rows(
    *,
    run_id: str,
    details: list[dict[str, Any]],
    attribution: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    failure_index = {row["case_id"]: row for row in attribution}
    rows: list[dict[str, Any]] = []
    for detail in details:
        failure = failure_index[detail["case_id"]]
        passed = bool(detail["routed_hit_at_20"])
        rows.append(
            {
                "schema_version": "eval_score_v1",
                "run_id": run_id,
                "case_id": detail["case_id"],
                "score_id": f"{run_id}_{detail['case_id']}_retrieval_score",
                "track": TRACK,
                "domain_set_id": DOMAIN_SET_ID,
                "eval_layer": "retrieval",
                "metrics": [
                    {
                        "metric_name": "routed_span_hit_at_20",
                        "metric_type": "gate",
                        "value": 1.0 if passed else 0.0,
                        "threshold": 1.0,
                        "pass": passed,
                        "blocking_level": "warning",
                        "owner_layer": "retrieval",
                        "notes": "",
                    },
                    {
                        "metric_name": "route_correct",
                        "metric_type": "diagnostic",
                        "value": 1.0 if detail["route_correct"] else 0.0,
                        "threshold": 1.0,
                        "pass": bool(detail["route_correct"]),
                        "blocking_level": "info",
                        "owner_layer": "router",
                        "notes": "",
                    },
                ],
                "failure": {
                    "has_failure": not passed,
                    "primary_failure_layer": None if passed else failure["primary_failure_layer"],
                    "contributing_failure_layers": [] if passed else failure["contributing_failure_layers"],
                    "upstream_blocker": failure["primary_failure_layer"] == "router",
                    "downstream_independent_error": False,
                    "symptom": None if passed else "gold_span_not_in_routed_top20",
                    "root_cause": None if passed else failure["notes"],
                    "owner_module": None if passed else failure["primary_failure_layer"],
                    "fix_route": None if passed else "see_failure_attribution_report",
                    "failure_tags": [] if passed else failure["failure_tags"],
                },
                "gate_status": "pass" if passed else "fail",
            }
        )
    return rows


def _report(
    *,
    run_id: str,
    cases_path: Path,
    output_dir: Path,
    config: RuntimeConfig,
    runtime_config_path: Path,
    cases: list[dict[str, Any]],
    metric_rows: list[dict[str, Any]],
    attribution: list[dict[str, Any]],
    result_type: str = "formal",
) -> dict[str, Any]:
    predictions_path = output_dir / "predictions.jsonl"
    details_path = output_dir / "details.jsonl"
    scores_path = output_dir / "scores.jsonl"
    report_path = output_dir / "report.json"
    failure_path = output_dir / "failure_attribution.jsonl"
    scorecard_path = output_dir / "scorecard.csv"
    manifest_path = output_dir / "manifest.json"
    layer_counts = Counter(str(row["primary_failure_layer"]) for row in attribution if row["primary_failure_layer"] != "none")
    manifest = {
        "schema_version": "eval_run_manifest_v1",
        "run_id": run_id,
        "created_at": _utc_now(),
        "result_type": result_type,
        "git_sha": _git_sha(),
        "track": TRACK,
        "domain_set_id": DOMAIN_SET_ID,
        "runtime_profile": "doc2dial_aligned_runtime_v1",
        "domain_config_dir": _relative(config.domain_config_dir),
        "runtime_backend": "native",
        "agent_backend": config.agent_backend,
        "response_mode": config.response_mode,
        "embedding_backend": config.embedding_backend,
        "retrieval_variant": config.retrieval_variant or "",
        "sentence_transformer_model": config.sentence_transformer_model,
        "dense_index_backend": config.dense_index_backend,
        "router_backend": config.router_backend,
        "router_embedding_backend": config.router_embedding_backend,
        "router_sentence_transformer_model": config.router_sentence_transformer_model,
        "reranker_backend": config.rerank_backend,
        "corpus_snapshot_id": CORPUS_SNAPSHOT_ID,
        "case_set_id": cases_path.stem,
        "case_source_path": _relative(cases_path),
        "split": "validation",
        "case_count": len(cases),
        "output_paths": {
            "predictions": _relative(predictions_path),
            "details": _relative(details_path),
            "scores": _relative(scores_path),
            "report": _relative(report_path),
            "failure_attribution": _relative(failure_path),
            "scorecard": _relative(scorecard_path),
        },
        "notes": {
            "runtime_config_path": _relative(runtime_config_path),
            "hit_rule": "doc_id_and_span_ids_overlap",
        },
    }
    write_json(manifest_path, manifest)
    report = {
        "schema_version": "eval_report_v1",
        "report_id": f"{run_id}_report",
        "run_id": run_id,
        "created_at": _utc_now(),
        "result_type": result_type,
        "track": TRACK,
        "domain_set_id": DOMAIN_SET_ID,
        "runtime_profile": "doc2dial_aligned_runtime_v1",
        "domain_config_dir": _relative(config.domain_config_dir),
        "embedding_backend": config.embedding_backend,
        "retrieval_variant": config.retrieval_variant or "",
        "sentence_transformer_model": config.sentence_transformer_model,
        "dense_index_backend": config.dense_index_backend,
        "router_backend": config.router_backend,
        "router_embedding_backend": config.router_embedding_backend,
        "router_sentence_transformer_model": config.router_sentence_transformer_model,
        "reranker_backend": config.rerank_backend,
        "case_set_id": cases_path.stem,
        "case_source_path": _relative(cases_path),
        "prediction_path": _relative(predictions_path),
        "trace_path": "not_applicable",
        "score_path": _relative(scores_path),
        "details_path": _relative(details_path),
        "report_source_path": _relative(report_path),
        "dataset_composition": {
            "case_count": len(cases),
            "domains": dict(sorted(Counter(str(row["domain"]) for row in cases).items())),
            "splits": dict(sorted(Counter(str(row.get("split", "validation")) for row in cases).items())),
            "construction_methods": {"dataset_native": len(cases)},
            "label_strengths": {"gold_span": len(cases)},
            "class_distribution": dict(sorted(Counter(str(row.get("case_category", "")) for row in cases).items())),
            "heldout_or_hidden_involved": False,
        },
        "metrics": [
            {
                "layer": "E2 Retrieval",
                "metric_name": row["metric_name"],
                "value": row["value"],
                "metric_type": row["metric_type"],
                "gate_status": row["gate_status"],
                "threshold": None,
                "blocking_level": "warning" if row["metric_type"] == "gate" else "info",
                "owner_layer": row["owner_layer"],
                "source_path": row["source_path"],
                "notes": row.get("notes", ""),
            }
            for row in metric_rows
        ],
        "failure_slices": [
            {
                "failure_tag": layer,
                "count": count,
                "primary_failure_layer": layer,
                "contributing_layers": [layer],
                "owner_layer": layer,
                "fix_route": "see_failure_attribution_report",
                "source_path": _relative(failure_path),
            }
            for layer, count in sorted(layer_counts.items())
        ],
        "claim_boundary": {
            "allowed_claims": [
                "Oracle-domain retrieval upper bound measured with Doc2Dial gold doc/span labels.",
                "Routed runtime retrieval measured from query through router and runtime retriever.",
                "Failure attribution separates router, query_rewrite, chunk_index, and retriever failures.",
            ],
            "disallowed_claims": [
                "Generation answer quality was measured.",
                "Reranker or citation failures were fully evaluated in D02.",
                "Route errors are retriever failures.",
            ],
        },
        "ingestion": {
            "ingestion_status": "ready_for_scorecard_ingestion"
            if result_type == "formal"
            else "not_ingestable",
            "scorecard_namespace": "aligned_main" if result_type == "formal" else "aligned_diagnostic",
            "required_fields_present": True,
            "rejection_reasons": [] if result_type == "formal" else ["non_formal_result_type"],
        },
    }
    write_json(report_path, report)
    return report


def run_aligned_runtime_retrieval(
    *,
    cases_path: Path,
    runtime_config_path: Path,
    output_dir: Path,
    run_id: str,
    top_k: int,
    limit: int | None = None,
    retrieval_variant: str | None = None,
    result_type: str = "formal",
) -> dict[str, Any]:
    cases = load_jsonl(cases_path)
    if limit is not None:
        cases = cases[:limit]
    config = load_runtime_config(runtime_config_path)
    config = runtime_config_for_variant(config, retrieval_variant)
    engine = _load_engine(config)
    predictions, details, attribution = run_cases(cases=cases, engine=engine, config=config, top_k=top_k)

    output_dir.mkdir(parents=True, exist_ok=True)
    predictions_path = output_dir / "predictions.jsonl"
    details_path = output_dir / "details.jsonl"
    failure_path = output_dir / "failure_attribution.jsonl"
    scores_path = output_dir / "scores.jsonl"
    scorecard_path = output_dir / "scorecard.csv"
    oracle_scorecard_path = output_dir / "oracle_scorecard.csv"
    routed_scorecard_path = output_dir / "routed_scorecard.csv"

    write_jsonl(predictions_path, predictions)
    write_jsonl(details_path, details)
    write_jsonl(failure_path, attribution)
    scores = _score_rows(run_id=run_id, details=details, attribution=attribution)
    write_jsonl(scores_path, scores)

    oracle_predictions = [
        {
            "id": row["id"],
            "top_hits": row["retrieval"]["oracle_top_hits"],
            "latency_ms": float((row.get("trace") or {}).get("oracle", {}).get("latency_ms", 0.0) or 0.0),
        }
        for row in predictions
    ]
    _, oracle_metrics = compute_gold_metrics(cases, oracle_predictions, top_k=top_k)
    oracle_rows = _rank_metric_rows(oracle_metrics, table="oracle_retrieval", source_path=details_path)
    routed_rows = _conditional_metric_rows(
        details=details,
        attribution=attribution,
        oracle_metrics=oracle_metrics,
        details_path=details_path,
        attribution_path=failure_path,
    )
    write_csv(oracle_scorecard_path, oracle_rows)
    write_csv(routed_scorecard_path, routed_rows)
    write_csv(scorecard_path, [*oracle_rows, *routed_rows])
    report = _report(
        run_id=run_id,
        cases_path=cases_path,
        output_dir=output_dir,
        config=config,
        runtime_config_path=runtime_config_path,
        cases=cases,
        metric_rows=[*oracle_rows, *routed_rows],
        attribution=attribution,
        result_type=result_type,
    )
    return report


def runtime_config_for_variant(config: RuntimeConfig, variant: str | None) -> RuntimeConfig:
    normalized = (variant or "").strip()
    if not normalized:
        return config
    if normalized not in VARIANT_CONFIGS:
        raise ValueError(f"Unsupported retrieval variant: {variant}")
    payload = VARIANT_CONFIGS[normalized]
    sentence_model = str(config.sentence_transformer_model or "")
    if payload["embedding_backend"] == "hybrid" and not sentence_model:
        sentence_model = str(DEFAULT_SENTENCE_TRANSFORMER_MODEL)
    return replace(
        config,
        embedding_backend=str(payload["embedding_backend"]),
        retrieval_variant=str(payload["retrieval_variant"]),
        sentence_transformer_model=sentence_model,
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="Run D02 aligned runtime retrieval scorecards.")
    parser.add_argument("--cases", default="data/eval/doc2dial_gold_retrieval_validation_v1.jsonl")
    parser.add_argument("--runtime-config", default="configs/runtime/doc2dial_aligned.yaml")
    parser.add_argument("--output-dir", default="reports/experiments/aligned_runtime_retrieval_v1")
    parser.add_argument("--run-id", default="aligned_runtime_retrieval_v1")
    parser.add_argument("--top-k", type=int, default=20)
    parser.add_argument("--limit", type=int, default=0)
    parser.add_argument("--retrieval-variant", default="", choices=["", *VARIANT_CONFIGS])
    parser.add_argument("--result-type", default="formal", choices=["formal", "diagnostic", "exploratory", "smoke_only"])
    args = parser.parse_args()

    report = run_aligned_runtime_retrieval(
        cases_path=repo_path(args.cases),
        runtime_config_path=repo_path(args.runtime_config),
        output_dir=repo_path(args.output_dir),
        run_id=args.run_id,
        top_k=args.top_k,
        limit=args.limit or None,
        retrieval_variant=args.retrieval_variant or None,
        result_type=args.result_type,
    )
    metric_preview = {
        row["metric_name"]: row["value"]
        for row in report["metrics"]
        if row["metric_name"]
        in {
            "oracle_span_hit_at_20",
            "aligned_runtime_span_hit_at_20",
            "route_accuracy",
            "span_hit_at_20_given_route_correct",
            "routed_minus_oracle_gap",
            "gold_chunk_coverage_rate",
        }
    }
    print(json.dumps({"report": report["report_source_path"], "metrics": metric_preview}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
