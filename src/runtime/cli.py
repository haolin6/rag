from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from src.eval.agent_dialogue_eval_runner import compute_metrics as compute_agent_metrics
from src.eval.agent_dialogue_eval_runner import load_jsonl as load_agent_eval_rows
from src.eval.agent_dialogue_eval_runner import write_details_jsonl as write_agent_details_jsonl
from src.eval.agent_dialogue_eval_runner import write_metrics_csv as write_agent_metrics_csv
from src.eval.domain_router_eval_runner import compute_metrics as compute_router_metrics
from src.eval.domain_router_eval_runner import load_jsonl as load_router_eval_rows
from src.eval.domain_router_eval_runner import write_details_jsonl as write_router_details_jsonl
from src.eval.domain_router_eval_runner import write_metrics_csv as write_router_metrics_csv
from src.eval.multiagent_review_eval_runner import compute_metrics as compute_review_metrics
from src.eval.multiagent_review_eval_runner import load_jsonl as load_review_eval_rows
from src.eval.multiagent_review_eval_runner import run_review_cases
from src.eval.multiagent_review_eval_runner import write_details_jsonl as write_review_details_jsonl
from src.eval.multiagent_review_eval_runner import write_jsonl as write_review_jsonl
from src.eval.multiagent_review_eval_runner import write_metrics_csv as write_review_metrics_csv
from src.eval.retrieval_eval_runner import compute_metrics as compute_retrieval_metrics
from src.eval.retrieval_eval_runner import load_jsonl as load_retrieval_eval_rows
from src.eval.retrieval_eval_runner import write_details_jsonl as write_retrieval_details_jsonl
from src.eval.retrieval_eval_runner import write_metrics_csv as write_retrieval_metrics_csv
from src.runtime.query_expansion import (
    QUERY_EXPANSION_MODES,
    QUERY_REWRITE_BACKENDS,
    rewrite_query_for_domain,
)
from src.runtime.router import ROUTER_BACKENDS
from src.runtime.config_loader import (
    DEFAULT_RUNTIME_CONFIG_PATH,
    REPO_ROOT,
    RuntimeConfig,
    load_runtime_config,
)
from src.runtime.engine import RoutedAgentEngine
from src.runtime.retrieval_repair import GroundingConfig, RetrievalRepairConfig
from src.runtime.run_logging import build_structured_run_log, write_run_log
from src.runtime.types import AgentRequest


DEFAULT_ROUTER_CASES = REPO_ROOT / "data" / "eval" / "domain_router_eval_v1.jsonl"
DEFAULT_AGENT_CASES = REPO_ROOT / "data" / "eval" / "agent_dialogue_eval_v1.jsonl"
DEFAULT_REVIEW_CASES = REPO_ROOT / "data" / "eval" / "multiagent_review_v1.jsonl"


def _pick_arg(args: argparse.Namespace, name: str, config: RuntimeConfig):
    value = getattr(args, name, None)
    return getattr(config, name) if value is None else value


def _resolve_runtime_args(args: argparse.Namespace) -> RuntimeConfig:
    config = load_runtime_config(Path(args.runtime_config))
    args.domain_config_dir = str(_pick_arg(args, "domain_config_dir", config))
    args.knowledge_variant = _pick_arg(args, "knowledge_variant", config)
    args.embedding_backend = _pick_arg(args, "embedding_backend", config)
    args.retrieval_variant = _pick_arg(args, "retrieval_variant", config)
    args.sentence_transformer_model = _pick_arg(args, "sentence_transformer_model", config)
    args.dense_index_backend = _pick_arg(args, "dense_index_backend", config)
    args.router_backend = _pick_arg(args, "router_backend", config)
    args.router_embedding_backend = _pick_arg(args, "router_embedding_backend", config)
    args.router_sentence_transformer_model = _pick_arg(args, "router_sentence_transformer_model", config)
    args.agent_backend = _pick_arg(args, "agent_backend", config)
    args.response_mode = _pick_arg(args, "response_mode", config)
    args.model_path = str(_pick_arg(args, "model_path", config))
    args.cpu_only = bool(_pick_arg(args, "cpu_only", config))
    args.local_model_max_new_tokens = int(_pick_arg(args, "local_model_max_new_tokens", config))
    args.router_confidence_threshold = float(_pick_arg(args, "router_confidence_threshold", config))
    args.query_expansion_mode = _pick_arg(args, "query_expansion_mode", config)
    args.query_rewrite_backend = _pick_arg(args, "query_rewrite_backend", config)
    args.rerank_backend = _pick_arg(args, "rerank_backend", config)
    args.cross_encoder_model = str(_pick_arg(args, "cross_encoder_model", config))
    args.cross_encoder_batch_size = int(_pick_arg(args, "cross_encoder_batch_size", config))
    args.cross_encoder_top_n = int(_pick_arg(args, "cross_encoder_top_n", config))
    args.cross_encoder_fusion_weight = float(_pick_arg(args, "cross_encoder_fusion_weight", config))
    if hasattr(args, "orchestration"):
        args.orchestration = _pick_arg(args, "orchestration", config)
    if hasattr(args, "log_runs"):
        args.log_runs = bool(_pick_arg(args, "log_runs", config))
    if hasattr(args, "log_dir"):
        args.log_dir = str(_pick_arg(args, "log_dir", config))
    if hasattr(args, "retrieval_repair_enabled"):
        args.retrieval_repair_enabled = (
            config.retrieval_repair.enabled
            if args.retrieval_repair_enabled is None
            else bool(args.retrieval_repair_enabled)
        )
    if hasattr(args, "retrieval_repair_max_attempts"):
        args.retrieval_repair_max_attempts = (
            config.retrieval_repair.max_retrieval_attempts
            if args.retrieval_repair_max_attempts is None
            else int(args.retrieval_repair_max_attempts)
        )
    if hasattr(args, "retrieval_repair_accept_score_delta"):
        args.retrieval_repair_accept_score_delta = (
            config.retrieval_repair.accept_repair_score_delta
            if args.retrieval_repair_accept_score_delta is None
            else float(args.retrieval_repair_accept_score_delta)
        )
    if hasattr(args, "claim_grounding_mode"):
        args.claim_grounding_mode = (
            config.grounding.mode
            if args.claim_grounding_mode is None
            else str(args.claim_grounding_mode)
        )
    if hasattr(args, "claim_verifier_backend"):
        args.claim_verifier_backend = (
            config.grounding.claim_verifier_backend
            if args.claim_verifier_backend is None
            else str(args.claim_verifier_backend)
        )
    if hasattr(args, "claim_repair_backend"):
        args.claim_repair_backend = (
            config.grounding.claim_repair_backend
            if args.claim_repair_backend is None
            else str(args.claim_repair_backend)
        )
    return config


def _load_engine(args: argparse.Namespace) -> RoutedAgentEngine:
    _resolve_runtime_args(args)
    return RoutedAgentEngine.from_defaults(
        domain_config_dir=Path(args.domain_config_dir),
        embedding_backend=args.embedding_backend,
        retrieval_variant=args.retrieval_variant or None,
        sentence_transformer_model=args.sentence_transformer_model,
        dense_index_backend=args.dense_index_backend,
        router_backend=args.router_backend,
        router_embedding_backend=args.router_embedding_backend or None,
        router_sentence_transformer_model=args.router_sentence_transformer_model or None,
        response_mode=args.response_mode,
        agent_backend=args.agent_backend,
        model_path=Path(args.model_path) if args.model_path else None,
        local_model_max_new_tokens=args.local_model_max_new_tokens,
        cpu_only=args.cpu_only,
        router_confidence_threshold=args.router_confidence_threshold,
        query_expansion_mode=args.query_expansion_mode,
        query_rewrite_backend=args.query_rewrite_backend,
        knowledge_variant=args.knowledge_variant,
        rerank_backend=args.rerank_backend,
        cross_encoder_model=Path(args.cross_encoder_model) if args.cross_encoder_model else None,
        cross_encoder_batch_size=args.cross_encoder_batch_size,
        cross_encoder_top_n=args.cross_encoder_top_n,
        cross_encoder_fusion_weight=args.cross_encoder_fusion_weight,
        retrieval_repair_config=RetrievalRepairConfig(
            enabled=bool(getattr(args, "retrieval_repair_enabled", False)),
            max_retrieval_attempts=int(getattr(args, "retrieval_repair_max_attempts", 3)),
            accept_repair_score_delta=float(
                getattr(args, "retrieval_repair_accept_score_delta", 0.2)
            ),
        ),
        grounding_config=GroundingConfig(
            claim_level_enabled=str(getattr(args, "claim_grounding_mode", "off")) != "off",
            mode=str(getattr(args, "claim_grounding_mode", "off")),
            claim_verifier_backend=str(getattr(args, "claim_verifier_backend", "rules")),
            claim_repair_backend=str(getattr(args, "claim_repair_backend", "template")),
        ),
    )


def _runtime_log_metadata(args: argparse.Namespace) -> dict[str, Any]:
    return {
        "runtime_config": str(Path(args.runtime_config)),
        "domain_config_dir": args.domain_config_dir,
        "knowledge_variant": args.knowledge_variant,
        "embedding_backend": args.embedding_backend,
        "retrieval_variant": args.retrieval_variant,
        "sentence_transformer_model": args.sentence_transformer_model,
        "dense_index_backend": args.dense_index_backend,
        "router_backend": args.router_backend,
        "router_embedding_backend": args.router_embedding_backend,
        "router_sentence_transformer_model": args.router_sentence_transformer_model,
        "agent_backend": args.agent_backend,
        "response_mode": args.response_mode,
        "orchestration": getattr(args, "orchestration", "classic"),
        "router_confidence_threshold": args.router_confidence_threshold,
        "query_expansion_mode": args.query_expansion_mode,
        "query_rewrite_backend": args.query_rewrite_backend,
        "rerank_backend": args.rerank_backend,
        "cross_encoder_model": args.cross_encoder_model,
        "cross_encoder_batch_size": args.cross_encoder_batch_size,
        "cross_encoder_top_n": args.cross_encoder_top_n,
        "cross_encoder_fusion_weight": args.cross_encoder_fusion_weight,
        "retrieval_repair_enabled": getattr(args, "retrieval_repair_enabled", False),
        "retrieval_repair_max_attempts": getattr(args, "retrieval_repair_max_attempts", 3),
        "retrieval_repair_accept_score_delta": getattr(
            args, "retrieval_repair_accept_score_delta", 0.2
        ),
        "claim_grounding_mode": getattr(args, "claim_grounding_mode", "off"),
        "claim_verifier_backend": getattr(args, "claim_verifier_backend", "rules"),
        "claim_repair_backend": getattr(args, "claim_repair_backend", "template"),
    }


def _build_request(case_or_args: dict[str, Any] | argparse.Namespace) -> AgentRequest:
    if isinstance(case_or_args, argparse.Namespace):
        history = tuple(case_or_args.dialog_history or [])
        query = case_or_args.query or ""
        debug = bool(case_or_args.debug)
    else:
        history = tuple(case_or_args.get("dialog_history", []))
        query = str(case_or_args.get("query", ""))
        debug = bool(case_or_args.get("debug", False))
    return AgentRequest(query=query, dialog_history=history, debug=debug)


def _print_chat_result(router_decision, response, debug: bool) -> None:
    print("=== Router Decision ===")
    print(json.dumps(router_decision.to_dict(), ensure_ascii=False, indent=2))
    print("=== Final Response ===")
    payload = response.to_dict()
    if not debug:
        payload.pop("debug_trace", None)
    print(json.dumps(payload, ensure_ascii=False, indent=2))


def _print_review_result(review_result, debug: bool) -> None:
    print("=== Multi-Agent Review Result ===")
    payload = review_result.to_dict()
    if not debug:
        payload["draft_response"].pop("debug_trace", None)
        payload["final_response"].pop("debug_trace", None)
    print(json.dumps(payload, ensure_ascii=False, indent=2))


def _maybe_log_chat_result(
    args: argparse.Namespace,
    *,
    request: AgentRequest,
    payload: dict[str, Any],
) -> None:
    if not getattr(args, "log_runs", False):
        return
    structured_payload = build_structured_run_log(
        runtime_config=_runtime_log_metadata(args),
        domain_config={"domain_config_dir": args.domain_config_dir, "retrieval_top_k": ""},
        original_query=request.query,
        result=payload,
    )
    log_payload = {
        "command": "chat",
        **structured_payload,
        "request": {
            "query": request.query,
            "dialog_history": list(request.dialog_history),
            "debug": request.debug,
        },
        "result": payload,
    }
    path = write_run_log(log_payload, log_dir=Path(args.log_dir), prefix="chat")
    print(f"=== Run Log ===\n{path}")


def handle_chat(args: argparse.Namespace) -> None:
    engine = _load_engine(args)
    if args.query:
        request = _build_request(args)
        if args.review_loop:
            if args.orchestration == "langgraph":
                review_result = engine.run_with_review_graph(
                    request,
                    mode=args.mode,
                    direct_domain=args.domain,
                )
            else:
                review_result = engine.run_with_review(
                    request,
                    mode=args.mode,
                    direct_domain=args.domain,
                )
            payload = review_result.to_dict()
            _print_review_result(review_result, args.debug)
            _maybe_log_chat_result(args, request=request, payload=payload)
            return
        if args.orchestration == "langgraph":
            router_decision, response = engine.run_graph(
                request,
                mode=args.mode,
                direct_domain=args.domain,
            )
        else:
            router_decision, response = engine.run(
                request,
                mode=args.mode,
                direct_domain=args.domain,
            )
        payload = {
            "router_decision": router_decision.to_dict(),
            "response": response.to_dict(),
        }
        _print_chat_result(router_decision, response, args.debug)
        _maybe_log_chat_result(args, request=request, payload=payload)
        return

    print("Interactive mode. Type `exit` to stop.")
    while True:
        query = input("query> ").strip()
        if query.lower() in {"exit", "quit"}:
            return
        request = AgentRequest(query=query, debug=args.debug)
        if args.review_loop:
            if args.orchestration == "langgraph":
                review_result = engine.run_with_review_graph(
                    request,
                    mode=args.mode,
                    direct_domain=args.domain,
                )
            else:
                review_result = engine.run_with_review(
                    request,
                    mode=args.mode,
                    direct_domain=args.domain,
                )
            payload = review_result.to_dict()
            _print_review_result(review_result, args.debug)
            _maybe_log_chat_result(args, request=request, payload=payload)
            continue
        if args.orchestration == "langgraph":
            router_decision, response = engine.run_graph(
                request,
                mode=args.mode,
                direct_domain=args.domain,
            )
        else:
            router_decision, response = engine.run(
                request,
                mode=args.mode,
                direct_domain=args.domain,
            )
        payload = {
            "router_decision": router_decision.to_dict(),
            "response": response.to_dict(),
        }
        _print_chat_result(router_decision, response, args.debug)
        _maybe_log_chat_result(args, request=request, payload=payload)


def _write_jsonl(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as handle:
        for row in rows:
            handle.write(json.dumps(row, ensure_ascii=False) + "\n")


def handle_eval_router(args: argparse.Namespace) -> None:
    engine = _load_engine(args)
    cases = load_router_eval_rows(Path(args.cases))
    predictions: list[dict[str, Any]] = []
    for case in cases:
        request = _build_request(case)
        decision = engine.route(request)
        predictions.append(
            {
                "id": case["id"],
                "predicted_domain": decision.domain,
                "predicted_confidence": decision.confidence,
                "predicted_top2_domains": list(decision.top2_domains),
                "reason": decision.reason,
            }
        )

    _write_jsonl(Path(args.output_path), predictions)
    details, metrics = compute_router_metrics(cases, predictions, args.router_confidence_threshold)
    write_router_metrics_csv(Path(args.metrics_out), metrics)
    write_router_details_jsonl(Path(args.details_out), details)

    print("Domain router evaluation finished.")
    for key, value in metrics.items():
        print(f"{key}: {value:.4f}")


def handle_eval_agent(args: argparse.Namespace) -> None:
    engine = _load_engine(args)
    cases = load_agent_eval_rows(Path(args.cases))
    predictions: list[dict[str, Any]] = []
    for case in cases:
        request = _build_request(case)
        if args.orchestration == "langgraph":
            router_decision, response = engine.run_graph(request, mode="routed")
        else:
            router_decision, response = engine.run(request, mode="routed")
        predictions.append(
            {
                "id": case["id"],
                "predicted_domain": response.domain if response.domain == "fallback" else router_decision.domain,
                "predicted_confidence": router_decision.confidence,
                "answer": response.answer,
                "citations": [item.to_dict() for item in response.citations],
                "needs_clarification": response.needs_clarification,
                "used_tool": response.used_tool,
                "final_task_success": response.final_task_success,
            }
        )

    _write_jsonl(Path(args.output_path), predictions)
    details, metrics = compute_agent_metrics(cases, predictions)
    write_agent_metrics_csv(Path(args.metrics_out), metrics)
    write_agent_details_jsonl(Path(args.details_out), details)

    print("Agent dialogue evaluation finished.")
    for key, value in metrics.items():
        print(f"{key}: {value:.4f}")


def handle_eval_review(args: argparse.Namespace) -> None:
    engine = _load_engine(args)
    cases = load_review_eval_rows(Path(args.cases))
    predictions = run_review_cases(engine, cases, orchestration=args.orchestration)
    details, metrics = compute_review_metrics(cases, predictions)
    write_review_jsonl(Path(args.output_path), predictions)
    write_review_metrics_csv(Path(args.metrics_out), metrics)
    write_review_details_jsonl(Path(args.details_out), details)

    print("Multi-agent review evaluation finished.")
    for key, value in metrics.items():
        print(f"{key}: {value:.4f}")


def handle_eval_retrieval(args: argparse.Namespace) -> None:
    engine = _load_engine(args)
    cases = load_retrieval_eval_rows(Path(args.cases))
    predictions: list[dict[str, Any]] = []
    for case in cases:
        expected_domain = str(case.get("expected_domain", "") or "")
        if not expected_domain or expected_domain == "fallback":
            predictions.append(
                {
                    "id": case["id"],
                    "retrieval_domain": "",
                    "retrieval_query": "",
                    "query_expansions": [],
                    "top_hits": [],
                    "skipped_reason": "no_retrieval_domain",
                }
            )
            continue

        request = _build_request(case)
        rewrite_result = rewrite_query_for_domain(
            request.query,
            expected_domain,
            request.dialog_history,
            rewrite_backend=args.query_rewrite_backend,
            expansion_mode=args.query_expansion_mode,
        )
        retrieval_query = rewrite_result.rewritten_query
        hits = engine.registry.get_agent(expected_domain).retrieve_hits(retrieval_query)
        predictions.append(
            {
                "id": case["id"],
                "retrieval_domain": expected_domain,
                "original_query": request.query,
                "retrieval_query": retrieval_query,
                "query_rewrite": rewrite_result.to_dict(),
                "query_expansions": list(rewrite_result.expansion_rules),
                "top_hits": [
                    {
                        "chunk_id": hit.chunk_id,
                        "title": hit.title,
                        "source": hit.source,
                        "content": hit.content,
                        "score": round(hit.score, 4),
                    }
                    for hit in hits[: args.top_k]
                ],
            }
        )

    _write_jsonl(Path(args.output_path), predictions)
    details, metrics = compute_retrieval_metrics(cases, predictions, top_k=args.top_k)
    write_retrieval_metrics_csv(Path(args.metrics_out), metrics)
    write_retrieval_details_jsonl(Path(args.details_out), details)

    print("Retrieval evaluation finished.")
    for key, value in metrics.items():
        print(f"{key}: {value:.4f}")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Run the public-service routed agent demo.")
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument(
        "--runtime-config",
        default=str(DEFAULT_RUNTIME_CONFIG_PATH),
        help="YAML file with runtime defaults for model, retrieval, orchestration, and logging.",
    )
    common.add_argument(
        "--domain-config-dir",
        default=None,
        help="Directory containing domain YAML manifests.",
    )
    common.add_argument(
        "--knowledge-variant",
        default=None,
        choices=["v1", "semantic_v2_clean"],
        help="Knowledge chunk source variant. Missing semantic_v2_clean domains fall back to v1.",
    )
    common.add_argument(
        "--embedding-backend",
        default=None,
        choices=["auto", "tfidf", "sentence-transformers", "hybrid"],
        help="Embedding backend for router and retrieval.",
    )
    common.add_argument(
        "--retrieval-variant",
        default=None,
        choices=["", "bm25_only", "dense_only", "hybrid_rrf"],
        help="Optional retriever variant override used by ablation runners.",
    )
    common.add_argument(
        "--sentence-transformer-model",
        default=None,
        help="Local sentence-transformers model path to enable dense retrieval.",
    )
    common.add_argument(
        "--dense-index-backend",
        default=None,
        choices=["none", "faiss"],
        help="Optional local dense vector index backend. Falls back to in-memory dense retrieval if unavailable.",
    )
    common.add_argument(
        "--router-backend",
        default=None,
        choices=ROUTER_BACKENDS,
        help="Router scoring backend for domain-profile matching.",
    )
    common.add_argument(
        "--router-embedding-backend",
        default=None,
        choices=["", "auto", "tfidf", "sentence-transformers", "hybrid"],
        help="Optional router-only embedding backend. Empty means reuse --embedding-backend.",
    )
    common.add_argument(
        "--router-sentence-transformer-model",
        default=None,
        help="Optional router-only sentence-transformers model path for dense router variants.",
    )
    common.add_argument(
        "--agent-backend",
        default=None,
        choices=["native", "langchain"],
        help="Domain-agent orchestration backend. `langchain` keeps the custom router but uses LangChain for retrieval/prompt chaining.",
    )
    common.add_argument(
        "--response-mode",
        default=None,
        choices=["template", "local-model"],
        help="Response generation mode for domain agents.",
    )
    common.add_argument(
        "--model-path",
        default=None,
        help="Local HF model path when response-mode=local-model.",
    )
    common.add_argument(
        "--cpu-only",
        default=None,
        action=argparse.BooleanOptionalAction,
        help="Force CPU loading for the local model answer generator.",
    )
    common.add_argument(
        "--local-model-max-new-tokens",
        type=int,
        default=None,
        help="Maximum new tokens when response-mode=local-model.",
    )
    common.add_argument(
        "--router-confidence-threshold",
        type=float,
        default=None,
        help="Below this threshold, the fallback agent asks for clarification.",
    )
    common.add_argument(
        "--query-expansion-mode",
        default=None,
        choices=QUERY_EXPANSION_MODES,
        help="Control deterministic query expansion for routing and retrieval.",
    )
    common.add_argument(
        "--query-rewrite-backend",
        default=None,
        choices=QUERY_REWRITE_BACKENDS,
        help="Independent retrieval rewrite node backend.",
    )
    common.add_argument(
        "--rerank-backend",
        default=None,
        choices=["none", "lexical", "cross-encoder", "cross_encoder_raw", "cross_encoder_top10", "cross_encoder_fused"],
        help="Optional reranker applied after retrieval candidates are collected.",
    )
    common.add_argument(
        "--cross-encoder-model",
        default=None,
        help="Local cross-encoder model path when --rerank-backend=cross-encoder.",
    )
    common.add_argument(
        "--cross-encoder-batch-size",
        type=int,
        default=None,
        help="Batch size for cross-encoder reranking.",
    )
    common.add_argument(
        "--cross-encoder-top-n",
        type=int,
        default=None,
        help="Candidate count reranked by cross_encoder_top10.",
    )
    common.add_argument(
        "--cross-encoder-fusion-weight",
        type=float,
        default=None,
        help="Cross-encoder weight for cross_encoder_fused.",
    )
    common.add_argument(
        "--retrieval-repair",
        dest="retrieval_repair_enabled",
        default=None,
        action=argparse.BooleanOptionalAction,
        help="Enable the bounded raw-query/history/rewrite retrieval repair loop.",
    )
    common.add_argument(
        "--retrieval-repair-max-attempts",
        type=int,
        default=None,
        help="Maximum retrieval attempts for the bounded repair loop.",
    )
    common.add_argument(
        "--retrieval-repair-accept-score-delta",
        type=float,
        default=None,
        help="Minimum top-score gain required before a repair attempt replaces the current selected attempt.",
    )
    common.add_argument(
        "--claim-grounding-mode",
        default=None,
        choices=["off", "audit_only", "repair", "strict"],
        help="Run claim-level grounding after the final response. Default config keeps this off.",
    )
    common.add_argument(
        "--claim-verifier-backend",
        default=None,
        choices=["rules"],
        help="Claim-level verifier backend.",
    )
    common.add_argument(
        "--claim-repair-backend",
        default=None,
        choices=["template"],
        help="Claim-level repair backend for repair/strict modes.",
    )

    subparsers = parser.add_subparsers(dest="command", required=True)

    chat = subparsers.add_parser(
        "chat",
        parents=[common],
        help="Run an interactive or single-shot routed chat demo.",
    )
    chat.add_argument("--mode", default="routed", choices=["routed", "direct"])
    chat.add_argument(
        "--orchestration",
        default=None,
        choices=["classic", "langgraph"],
        help="Use the existing engine path or the LangGraph AgentState path.",
    )
    chat.add_argument("--domain", default="", help="Required for direct mode.")
    chat.add_argument("--query", default="", help="Single-shot user query.")
    chat.add_argument(
        "--dialog-history",
        nargs="*",
        default=[],
        help="Optional dialogue history entries.",
    )
    chat.add_argument("--debug", action="store_true", help="Print debug trace.")
    chat.add_argument(
        "--log-run",
        dest="log_runs",
        default=None,
        action=argparse.BooleanOptionalAction,
        help="Write the full chat result and trace to the configured runtime log directory.",
    )
    chat.add_argument(
        "--log-dir",
        default=None,
        help="Directory for chat run logs when --log-run is enabled.",
    )
    chat.add_argument(
        "--review-loop",
        action="store_true",
        help="Run the routed-agent draft through the multi-agent review loop.",
    )
    chat.set_defaults(handler=handle_chat)

    eval_router = subparsers.add_parser(
        "eval-router",
        parents=[common],
        help="Run multi-domain router evaluation.",
    )
    eval_router.add_argument("--cases", default=str(DEFAULT_ROUTER_CASES))
    eval_router.add_argument(
        "--output-path",
        default=str(REPO_ROOT / "reports" / "domain_router_eval_v1_predictions.jsonl"),
    )
    eval_router.add_argument(
        "--metrics-out",
        default=str(REPO_ROOT / "reports" / "domain_router_eval_v1_report.csv"),
    )
    eval_router.add_argument(
        "--details-out",
        default=str(REPO_ROOT / "reports" / "domain_router_eval_v1_details.jsonl"),
    )
    eval_router.set_defaults(handler=handle_eval_router)

    eval_agent = subparsers.add_parser(
        "eval-agent",
        parents=[common],
        help="Run end-to-end agent dialogue evaluation.",
    )
    eval_agent.add_argument(
        "--orchestration",
        default=None,
        choices=["classic", "langgraph"],
        help="Use the existing engine path or the LangGraph AgentState path.",
    )
    eval_agent.add_argument("--cases", default=str(DEFAULT_AGENT_CASES))
    eval_agent.add_argument(
        "--output-path",
        default=str(REPO_ROOT / "reports" / "agent_dialogue_eval_v1_predictions.jsonl"),
    )
    eval_agent.add_argument(
        "--metrics-out",
        default=str(REPO_ROOT / "reports" / "agent_dialogue_eval_v1_report.csv"),
    )
    eval_agent.add_argument(
        "--details-out",
        default=str(REPO_ROOT / "reports" / "agent_dialogue_eval_v1_details.jsonl"),
    )
    eval_agent.set_defaults(handler=handle_eval_agent)

    eval_review = subparsers.add_parser(
        "eval-review",
        parents=[common],
        help="Run multi-agent review-loop evaluation.",
    )
    eval_review.add_argument(
        "--orchestration",
        default=None,
        choices=["classic", "langgraph"],
        help="Use the existing engine path or the LangGraph AgentState path.",
    )
    eval_review.add_argument("--cases", default=str(DEFAULT_REVIEW_CASES))
    eval_review.add_argument(
        "--output-path",
        default=str(REPO_ROOT / "reports" / "multiagent_review_v1_predictions.jsonl"),
    )
    eval_review.add_argument(
        "--metrics-out",
        default=str(REPO_ROOT / "reports" / "multiagent_review_v1_report.csv"),
    )
    eval_review.add_argument(
        "--details-out",
        default=str(REPO_ROOT / "reports" / "multiagent_review_v1_details.jsonl"),
    )
    eval_review.set_defaults(handler=handle_eval_review)

    eval_retrieval = subparsers.add_parser(
        "eval-retrieval",
        parents=[common],
        help="Run retrieval-only evaluation against expected source substrings.",
    )
    eval_retrieval.add_argument("--cases", default=str(DEFAULT_AGENT_CASES))
    eval_retrieval.add_argument("--top-k", type=int, default=20)
    eval_retrieval.add_argument(
        "--output-path",
        default=str(REPO_ROOT / "reports" / "retrieval_eval_v1_predictions.jsonl"),
    )
    eval_retrieval.add_argument(
        "--metrics-out",
        default=str(REPO_ROOT / "reports" / "retrieval_eval_v1_report.csv"),
    )
    eval_retrieval.add_argument(
        "--details-out",
        default=str(REPO_ROOT / "reports" / "retrieval_eval_v1_details.jsonl"),
    )
    eval_retrieval.set_defaults(handler=handle_eval_retrieval)
    return parser


def main() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    if hasattr(sys.stderr, "reconfigure"):
        sys.stderr.reconfigure(encoding="utf-8")
    parser = build_parser()
    args = parser.parse_args()
    args.handler(args)


if __name__ == "__main__":
    main()
