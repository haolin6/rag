from __future__ import annotations

import argparse
import json
import subprocess
from collections import Counter, defaultdict
from dataclasses import replace
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from src.eval.aligned_router_eval_dataset import (
    CORPUS_SNAPSHOT_ID,
    DOMAIN_SET_ID,
    TRACK,
    load_jsonl,
    normalize_router_case,
    repo_path,
    validate_router_cases,
    write_json,
    write_jsonl,
)
from src.eval.domain_router_eval_runner import compute_metrics as compute_router_metrics
from src.runtime.config_loader import REPO_ROOT, RuntimeConfig, load_runtime_config
from src.runtime.engine import RoutedAgentEngine
from src.runtime.retrieval_repair import GroundingConfig, RetrievalRepairConfig
from src.runtime.types import AgentRequest


DEFAULT_ROUTER_SENTENCE_TRANSFORMER_MODEL = REPO_ROOT / "models" / "bge-small-zh-v1.5"
ROUTER_VARIANT_CONFIGS = {
    "tfidf": {
        "router_backend": "tfidf_profile",
        "router_embedding_backend": "tfidf",
        "router_sentence_transformer_model": "",
    },
    "bm25": {
        "router_backend": "bm25_profile",
        "router_embedding_backend": "tfidf",
        "router_sentence_transformer_model": "",
    },
    "keyword_tfidf": {
        "router_backend": "keyword_tfidf",
        "router_embedding_backend": "tfidf",
        "router_sentence_transformer_model": "",
    },
    "keyword_bm25": {
        "router_backend": "keyword_bm25",
        "router_embedding_backend": "tfidf",
        "router_sentence_transformer_model": "",
    },
    "dense": {
        "router_backend": "dense_profile",
        "router_embedding_backend": "sentence-transformers",
        "router_sentence_transformer_model": str(DEFAULT_ROUTER_SENTENCE_TRANSFORMER_MODEL),
    },
    "hybrid": {
        "router_backend": "hybrid_profile",
        "router_embedding_backend": "sentence-transformers",
        "router_sentence_transformer_model": str(DEFAULT_ROUTER_SENTENCE_TRANSFORMER_MODEL),
    },
}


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
            [
                "git",
                "-c",
                f"safe.directory={REPO_ROOT}",
                "rev-parse",
                "HEAD",
            ],
            cwd=REPO_ROOT,
            check=True,
            capture_output=True,
            text=True,
        )
    except Exception:
        return "not_available"
    return result.stdout.strip() or "not_available"


def _load_engine(config: RuntimeConfig) -> RoutedAgentEngine:
    return RoutedAgentEngine.from_defaults(
        domain_config_dir=config.domain_config_dir,
        embedding_backend=config.embedding_backend,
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


def _prediction_for_case(
    *,
    run_id: str,
    case: dict[str, Any],
    normalized: dict[str, Any],
    engine: RoutedAgentEngine,
) -> tuple[dict[str, Any], dict[str, Any]]:
    request = AgentRequest(
        query=str(normalized["query"]),
        dialog_history=tuple(normalized.get("dialog_history", []) or []),
    )
    decision = engine.route(request)
    prediction = {
        "schema_version": "eval_prediction_v1",
        "run_id": run_id,
        "case_id": normalized["id"],
        "id": normalized["id"],
        "prediction_id": f"{run_id}_{normalized['id']}",
        "runtime": {},
        "router": {
            "predicted_domain": decision.domain,
            "confidence": decision.confidence,
            "top2_domains": list(decision.top2_domains),
            "reason": decision.reason,
            "raw_scores": decision.raw_scores,
        },
        "predicted_domain": decision.domain,
        "predicted_confidence": decision.confidence,
        "predicted_top2_domains": list(decision.top2_domains),
        "reason": decision.reason,
        "retrieval": {
            "retrieval_domain": "",
            "retrieval_query": "",
            "top_hits": [],
        },
        "generation": {
            "needs_clarification": False,
            "final_task_success": None,
        },
        "metadata": {
            "track": normalized.get("track", ""),
            "domain_set_id": normalized.get("domain_set_id", ""),
            "case_category": normalized.get("case_category", ""),
            "boundary_subclass": normalized.get("boundary_subclass", ""),
            "expected_domain": normalized.get("expected_domain", ""),
            "should_abstain": normalized.get("should_abstain", False),
        },
    }
    trace = {
        "schema_version": "eval_trace_v1",
        "run_id": run_id,
        "case_id": normalized["id"],
        "trace_id": f"{run_id}_{normalized['id']}_trace",
        "steps": [
            {
                "step_id": "router_1",
                "layer": "router",
                "component": "DomainRouter",
                "input_ref": normalized["id"],
                "output_ref": prediction["prediction_id"],
                "status": "ok",
                "latency_ms": None,
                "error": None,
                "payload": {
                    "expected_domain": normalized.get("expected_domain", ""),
                    "should_abstain": normalized.get("should_abstain", False),
                    "predicted_domain": decision.domain,
                    "confidence": decision.confidence,
                    "top2_domains": list(decision.top2_domains),
                },
            }
        ],
    }
    return prediction, trace


def _augment_details(
    details: list[dict[str, Any]],
    normalized_cases: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    case_index = {str(row["id"]): row for row in normalized_cases}
    augmented: list[dict[str, Any]] = []
    for row in details:
        case = case_index[str(row["id"])]
        next_row = dict(row)
        next_row.update(
            {
                "case_id": row["id"],
                "track": case.get("track", ""),
                "domain_set_id": case.get("domain_set_id", ""),
                "case_family_id": case.get("case_family_id", ""),
                "case_category": case.get("case_category", ""),
                "boundary_subclass": case.get("boundary_subclass", ""),
                "construction_method": case.get("construction_method", ""),
                "label_strength": case.get("label_strength", ""),
            }
        )
        augmented.append(next_row)
    return augmented


def _slice_accuracy(details: list[dict[str, Any]], *, category: str, abstain_only: bool | None = None) -> float:
    selected = [row for row in details if row.get("case_category") == category]
    if abstain_only is not None:
        selected = [row for row in selected if bool(row.get("should_abstain", False)) is abstain_only]
    if not selected:
        return 1.0
    return sum(1 for row in selected if row.get("domain_ok")) / len(selected)


def _report_metrics(
    *,
    metrics: dict[str, float],
    details_path: Path,
    result_type: str,
    details: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    gate_status = "not_applicable" if result_type == "smoke_only" else "not_configured"
    source_path = _relative(details_path)
    rows = [
        ("aligned_domain_accuracy", metrics.get("domain_accuracy", 0.0), "gate"),
        ("aligned_top2_recall", metrics.get("top2_recall", 0.0), "diagnostic"),
        ("aligned_fallback_abstain_rate", metrics.get("low_confidence_abstain_rate", 0.0), "gate"),
        ("aligned_cross_domain_misroute_rate", metrics.get("cross_domain_misroute_rate", 0.0), "diagnostic"),
        ("aligned_context_domain_accuracy", _slice_accuracy(details, category="context_dependent_domain"), "diagnostic"),
        (
            "aligned_boundary_fallback_accuracy",
            _slice_accuracy(details, category="boundary_or_fallback", abstain_only=True),
            "diagnostic",
        ),
    ]
    return [
        {
            "layer": "E1 Router",
            "metric_name": name,
            "value": round(float(value), 6),
            "metric_type": metric_type,
            "gate_status": gate_status,
            "threshold": None,
            "blocking_level": "warning" if metric_type == "gate" else "info",
            "owner_layer": "router",
            "source_path": source_path,
            "notes": "smoke-only metric, not promotable to G05 formal gate"
            if result_type == "smoke_only"
            else "formal metric; threshold not configured yet",
        }
        for name, value, metric_type in rows
    ]


def _score_rows(
    *,
    run_id: str,
    details: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for detail in details:
        passed = bool(detail.get("domain_ok", False))
        rows.append(
            {
                "schema_version": "eval_score_v1",
                "run_id": run_id,
                "case_id": detail["case_id"],
                "score_id": f"{run_id}_{detail['case_id']}_router_score",
                "track": TRACK,
                "domain_set_id": DOMAIN_SET_ID,
                "eval_layer": "router",
                "metrics": [
                    {
                        "metric_name": "route_correct",
                        "metric_type": "gate",
                        "value": 1.0 if passed else 0.0,
                        "threshold": 1.0,
                        "pass": passed,
                        "blocking_level": "warning",
                        "owner_layer": "router",
                        "notes": "",
                    }
                ],
                "failure": {
                    "has_failure": not passed,
                    "primary_failure_layer": None if passed else "router",
                    "contributing_failure_layers": [] if passed else ["router"],
                    "upstream_blocker": False,
                    "downstream_independent_error": False,
                    "symptom": None if passed else "wrong_domain_or_missing_fallback",
                    "root_cause": None if passed else "router_prediction_mismatch",
                    "owner_module": None if passed else "src.runtime.router",
                    "fix_route": None if passed else "router_profile_or_boundary_rule_update",
                    "failure_tags": [] if passed else ["router_mismatch", str(detail.get("case_category", ""))],
                },
                "gate_status": "pass" if passed else "fail",
            }
        )
    return rows


def _failure_slices(details: list[dict[str, Any]], details_path: Path) -> list[dict[str, Any]]:
    counter: Counter[str] = Counter()
    for row in details:
        if row.get("domain_ok"):
            continue
        tag = str(row.get("case_category", "router_mismatch"))
        subclass = str(row.get("boundary_subclass", ""))
        if subclass:
            tag = f"{tag}.{subclass}"
        counter[tag] += 1
    return [
        {
            "failure_tag": tag,
            "count": count,
            "primary_failure_layer": "router",
            "contributing_layers": ["router"],
            "owner_layer": "router",
            "fix_route": "router_profile_or_boundary_rule_update",
            "source_path": _relative(details_path),
        }
        for tag, count in sorted(counter.items())
    ]


def _dataset_composition(cases: list[dict[str, Any]]) -> dict[str, Any]:
    return {
        "case_count": len(cases),
        "domains": dict(sorted(Counter(str(row.get("domain", "")) for row in cases).items())),
        "splits": dict(sorted(Counter(str(row.get("split", "")) for row in cases).items())),
        "construction_methods": dict(
            sorted(Counter(str((row.get("construction") or {}).get("construction_method", "")) for row in cases).items())
        ),
        "label_strengths": dict(sorted(Counter(str(row.get("label_strength", "")) for row in cases).items())),
        "class_distribution": dict(sorted(Counter(str(row.get("case_category", "")) for row in cases).items())),
        "heldout_or_hidden_involved": False,
    }


def _write_run_outputs(
    *,
    run_id: str,
    result_type: str,
    cases_path: Path,
    output_dir: Path,
    runtime_config_path: Path,
    runtime_config: RuntimeConfig,
    cases: list[dict[str, Any]],
    predictions: list[dict[str, Any]],
    traces: list[dict[str, Any]],
    details: list[dict[str, Any]],
    scores: list[dict[str, Any]],
    metrics: dict[str, float],
) -> dict[str, Any]:
    output_dir.mkdir(parents=True, exist_ok=True)
    manifest_path = output_dir / "manifest.json"
    predictions_path = output_dir / "predictions.jsonl"
    traces_path = output_dir / "traces.jsonl"
    details_path = output_dir / "details.jsonl"
    scores_path = output_dir / "scores.jsonl"
    report_path = output_dir / "report.json"

    write_jsonl(predictions_path, predictions)
    write_jsonl(traces_path, traces)
    write_jsonl(details_path, details)
    write_jsonl(scores_path, scores)

    composition = _dataset_composition(cases)
    manifest = {
        "schema_version": "eval_run_manifest_v1",
        "run_id": run_id,
        "created_at": _utc_now(),
        "git_sha": _git_sha(),
        "track": TRACK,
        "domain_set_id": DOMAIN_SET_ID,
        "runtime_profile": "doc2dial_aligned_runtime_v1",
        "domain_config_dir": _relative(runtime_config.domain_config_dir),
        "runtime_backend": "native",
        "agent_backend": runtime_config.agent_backend,
        "response_mode": runtime_config.response_mode,
        "embedding_backend": runtime_config.embedding_backend,
        "router_backend": runtime_config.router_backend,
        "router_embedding_backend": runtime_config.router_embedding_backend,
        "router_sentence_transformer_model": runtime_config.router_sentence_transformer_model,
        "reranker_backend": runtime_config.rerank_backend,
        "corpus_snapshot_id": CORPUS_SNAPSHOT_ID,
        "case_set_id": cases_path.stem,
        "case_source_path": _relative(cases_path),
        "split": "dev",
        "case_count": len(cases),
        "output_paths": {
            "predictions": _relative(predictions_path),
            "traces": _relative(traces_path),
            "details": _relative(details_path),
            "scores": _relative(scores_path),
            "report": _relative(report_path),
        },
        "notes": {
            "runtime_config_path": _relative(runtime_config_path),
            "result_type": result_type,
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
        "domain_config_dir": _relative(runtime_config.domain_config_dir),
        "case_set_id": cases_path.stem,
        "case_source_path": _relative(cases_path),
        "prediction_path": _relative(predictions_path),
        "trace_path": _relative(traces_path),
        "score_path": _relative(scores_path),
        "details_path": _relative(details_path),
        "report_source_path": _relative(report_path),
        "dataset_composition": composition,
        "metrics": _report_metrics(
            metrics=metrics,
            details_path=details_path,
            result_type=result_type,
            details=details,
        ),
        "failure_slices": _failure_slices(details, details_path),
        "claim_boundary": {
            "allowed_claims": [
                "Router evaluation over the Doc2Dial-aligned dmv/ssa/studentaid/va domain set.",
                "Metrics describe domain/fallback routing only.",
            ],
            "disallowed_claims": [
                "Retrieval quality or generation quality improved.",
                "Smoke-only metrics are formal G05 gates.",
                "Boundary cases are hidden or training data.",
            ],
        },
        "ingestion": {
            "ingestion_status": "ready_for_scorecard_ingestion"
            if result_type == "formal"
            else "not_ingestable",
            "scorecard_namespace": "aligned_main"
            if result_type == "formal"
            else ("aligned_smoke" if result_type == "smoke_only" else "aligned_diagnostic"),
            "required_fields_present": True,
            "rejection_reasons": []
            if result_type == "formal"
            else [f"{result_type}_not_promotable"],
        },
    }
    write_json(report_path, report)
    return report


def runtime_config_for_router_variant(
    config: RuntimeConfig,
    variant: str | None,
    *,
    router_sentence_transformer_model: str | None = None,
) -> RuntimeConfig:
    normalized = (variant or "").strip()
    if not normalized:
        return config
    if normalized not in ROUTER_VARIANT_CONFIGS:
        raise ValueError(f"Unsupported router variant: {variant}")
    payload = ROUTER_VARIANT_CONFIGS[normalized]
    model = str(payload["router_sentence_transformer_model"])
    if router_sentence_transformer_model and str(payload["router_embedding_backend"]) == "sentence-transformers":
        model = router_sentence_transformer_model
    return replace(
        config,
        router_backend=str(payload["router_backend"]),
        router_embedding_backend=str(payload["router_embedding_backend"]),
        router_sentence_transformer_model=model,
    )


def run_aligned_router_eval(
    *,
    cases_path: Path,
    output_dir: Path,
    runtime_config_path: Path,
    result_type: str,
    run_id: str,
    validation_profile: str | None,
    router_variant: str | None = None,
    router_sentence_transformer_model: str | None = None,
) -> dict[str, Any]:
    cases = load_jsonl(cases_path)
    validation_errors, _ = validate_router_cases(cases, profile=validation_profile)
    if validation_errors:
        raise ValueError("Input cases failed validation:\n" + "\n".join(validation_errors))

    normalized_cases = [normalize_router_case(row) for row in cases]
    runtime_config = runtime_config_for_router_variant(
        load_runtime_config(runtime_config_path),
        router_variant,
        router_sentence_transformer_model=router_sentence_transformer_model,
    )
    engine = _load_engine(runtime_config)
    predictions: list[dict[str, Any]] = []
    traces: list[dict[str, Any]] = []
    for case, normalized in zip(cases, normalized_cases, strict=True):
        prediction, trace = _prediction_for_case(
            run_id=run_id,
            case=case,
            normalized=normalized,
            engine=engine,
        )
        prediction["runtime"].update(
            {
                "runtime_profile": "doc2dial_aligned_runtime_v1",
                "domain_config_dir": _relative(runtime_config.domain_config_dir),
                "embedding_backend": runtime_config.embedding_backend,
                "router_backend": runtime_config.router_backend,
                "router_embedding_backend": runtime_config.router_embedding_backend,
                "router_sentence_transformer_model": runtime_config.router_sentence_transformer_model,
                "response_mode": runtime_config.response_mode,
                "rerank_backend": runtime_config.rerank_backend,
                "agent_backend": runtime_config.agent_backend,
            }
        )
        predictions.append(prediction)
        traces.append(trace)

    raw_details, metrics = compute_router_metrics(
        normalized_cases,
        predictions,
        confidence_threshold=runtime_config.router_confidence_threshold,
    )
    details = _augment_details(raw_details, normalized_cases)
    scores = _score_rows(run_id=run_id, details=details)
    return _write_run_outputs(
        run_id=run_id,
        result_type=result_type,
        cases_path=cases_path,
        output_dir=output_dir,
        runtime_config_path=runtime_config_path,
        runtime_config=runtime_config,
        cases=cases,
        predictions=predictions,
        traces=traces,
        details=details,
        scores=scores,
        metrics=metrics,
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="Run aligned router eval with eval_case_v1 adapter.")
    parser.add_argument("--cases", required=True)
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--runtime-config", default="configs/runtime/doc2dial_aligned.yaml")
    parser.add_argument("--result-type", choices=["smoke_only", "formal"], default="smoke_only")
    parser.add_argument("--run-id", default="")
    parser.add_argument("--validation-profile", choices=["smoke", "formal", "none"], default="none")
    parser.add_argument("--router-variant", default="", choices=["", *ROUTER_VARIANT_CONFIGS])
    parser.add_argument("--router-sentence-transformer-model", default="")
    args = parser.parse_args()

    cases_path = repo_path(args.cases)
    output_dir = repo_path(args.output_dir)
    runtime_config_path = repo_path(args.runtime_config)
    run_id = args.run_id or f"{cases_path.stem}_{args.result_type}"
    validation_profile = None if args.validation_profile == "none" else args.validation_profile
    report = run_aligned_router_eval(
        cases_path=cases_path,
        output_dir=output_dir,
        runtime_config_path=runtime_config_path,
        result_type=args.result_type,
        run_id=run_id,
        validation_profile=validation_profile,
        router_variant=args.router_variant or None,
        router_sentence_transformer_model=args.router_sentence_transformer_model or None,
    )
    print(json.dumps({"report": report["report_source_path"], "metrics": report["metrics"]}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
