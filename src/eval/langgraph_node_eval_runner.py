from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path
from typing import Any

from src.runtime.config_loader import DEFAULT_RUNTIME_CONFIG_PATH, REPO_ROOT, load_runtime_config
from src.runtime.engine import RoutedAgentEngine
from src.runtime.types import AgentRequest


DEFAULT_CASES = REPO_ROOT / "data" / "eval" / "langgraph_node_eval_v1.jsonl"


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


def _build_engine(args: argparse.Namespace) -> RoutedAgentEngine:
    config = load_runtime_config(Path(args.runtime_config))
    return RoutedAgentEngine.from_defaults(
        domain_config_dir=config.domain_config_dir,
        embedding_backend=args.embedding_backend or config.embedding_backend,
        sentence_transformer_model=args.sentence_transformer_model
        if args.sentence_transformer_model is not None
        else config.sentence_transformer_model,
        response_mode=args.response_mode or config.response_mode,
        agent_backend=args.agent_backend or config.agent_backend,
        model_path=config.model_path if (args.response_mode or config.response_mode) == "local-model" else None,
        local_model_max_new_tokens=config.local_model_max_new_tokens,
        cpu_only=config.cpu_only,
        router_confidence_threshold=config.router_confidence_threshold,
        query_expansion_mode=args.query_expansion_mode or config.query_expansion_mode,
        rerank_backend=config.rerank_backend,
        cross_encoder_model=config.cross_encoder_model,
        cross_encoder_batch_size=config.cross_encoder_batch_size,
    )


def _stage(trace: list[dict[str, Any]], name: str) -> dict[str, Any] | None:
    for item in trace:
        if item.get("stage") == name:
            return item
    return None


def _run_case(engine: RoutedAgentEngine, case: dict[str, Any]) -> dict[str, Any]:
    request = AgentRequest(
        query=str(case.get("query", "")),
        dialog_history=tuple(case.get("dialog_history", []) or []),
        debug=True,
    )
    mode = str(case.get("mode", "routed") or "routed")
    direct_domain = str(case.get("direct_domain", "") or "") or None
    review_loop = bool(case.get("review_loop", False))
    if review_loop:
        result = engine.run_with_review_graph(request, mode=mode, direct_domain=direct_domain)
        router_decision = result.router_decision
        final_response = result.final_response
        review_verdict = result.review_verdict.to_dict()
    else:
        router_decision, final_response = engine.run_graph(
            request,
            mode=mode,
            direct_domain=direct_domain,
        )
        review_verdict = {}

    trace = list(final_response.debug_trace)
    target_node = str(case["target_node"])
    target_trace = _stage(trace, target_node)

    checks: dict[str, bool] = {
        "stage_present": target_trace is not None if case.get("expected_stage_present", True) else True,
    }
    if "expected_domain" in case:
        predicted_domain = final_response.domain if final_response.domain == "fallback" else router_decision.domain
        checks["domain"] = predicted_domain == str(case["expected_domain"])
    if "expected_needs_clarification" in case:
        checks["needs_clarification"] = final_response.needs_clarification == bool(
            case["expected_needs_clarification"]
        )
    if "expected_final_task_success" in case:
        checks["final_task_success"] = final_response.final_task_success == bool(
            case["expected_final_task_success"]
        )
    if "expected_min_citations" in case:
        checks["min_citations"] = len(final_response.citations) >= int(case["expected_min_citations"])
    if "expected_used_tool" in case:
        checks["used_tool"] = final_response.used_tool == str(case["expected_used_tool"])
    if "expected_answer_contains" in case:
        checks["answer_contains"] = str(case["expected_answer_contains"]) in final_response.answer
    if "expected_grounding_supported" in case:
        grounding_trace = _stage(trace, "grounding_verify") or {}
        checks["grounding_supported"] = grounding_trace.get("supported") == bool(
            case["expected_grounding_supported"]
        )
    if "expected_review_status" in case:
        checks["review_status"] = review_verdict.get("status") == str(case["expected_review_status"])

    return {
        "id": case["id"],
        "target_node": target_node,
        "passed": all(checks.values()),
        "checks": checks,
        "predicted_domain": final_response.domain if final_response.domain == "fallback" else router_decision.domain,
        "needs_clarification": final_response.needs_clarification,
        "used_tool": final_response.used_tool,
        "citation_count": len(final_response.citations),
        "trace_stages": [item.get("stage", "") for item in trace],
        "target_trace": target_trace or {},
        "review_verdict": review_verdict,
    }


def compute_metrics(rows: list[dict[str, Any]]) -> dict[str, float]:
    total = len(rows) if rows else 1
    return {
        "case_count": float(len(rows)),
        "pass_rate": sum(1 for row in rows if row["passed"]) / total,
        "stage_present_rate": sum(
            1 for row in rows if row.get("checks", {}).get("stage_present", False)
        )
        / total,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Evaluate LangGraph node trace expectations.")
    parser.add_argument("--cases", default=str(DEFAULT_CASES))
    parser.add_argument("--runtime-config", default=str(DEFAULT_RUNTIME_CONFIG_PATH))
    parser.add_argument("--embedding-backend", default=None, choices=["auto", "tfidf", "sentence-transformers", "hybrid"])
    parser.add_argument("--sentence-transformer-model", default=None)
    parser.add_argument("--agent-backend", default=None, choices=["native", "langchain"])
    parser.add_argument("--response-mode", default=None, choices=["template", "local-model"])
    parser.add_argument("--query-expansion-mode", default=None)
    parser.add_argument(
        "--output-path",
        default=str(REPO_ROOT / "reports" / "langgraph_node_eval_v1_predictions.jsonl"),
    )
    parser.add_argument(
        "--metrics-out",
        default=str(REPO_ROOT / "reports" / "langgraph_node_eval_v1_report.csv"),
    )
    args = parser.parse_args()

    engine = _build_engine(args)
    cases = load_jsonl(Path(args.cases))
    predictions = [_run_case(engine, case) for case in cases]
    metrics = compute_metrics(predictions)
    write_jsonl(Path(args.output_path), predictions)
    write_metrics_csv(Path(args.metrics_out), metrics)

    print("LangGraph node evaluation finished.")
    for key, value in metrics.items():
        print(f"{key}: {value:.4f}")


if __name__ == "__main__":
    main()
