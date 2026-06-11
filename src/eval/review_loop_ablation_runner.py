from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path
from typing import Any

from src.eval.multiagent_review_eval_runner import _apply_draft_overrides, load_jsonl
from src.review.multiagent_review import MultiAgentReviewLoop
from src.runtime.config_loader import DEFAULT_RUNTIME_CONFIG_PATH, REPO_ROOT, load_runtime_config
from src.runtime.engine import RoutedAgentEngine
from src.runtime.types import AgentRequest


DEFAULT_CASES = REPO_ROOT / "data" / "eval" / "multiagent_review_v1.jsonl"
DEFAULT_OUTPUT_PATH = REPO_ROOT / "reports" / "review_loop_ablation_v1_predictions.jsonl"
DEFAULT_METRICS_PATH = REPO_ROOT / "reports" / "review_loop_ablation_v1_report.csv"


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
        embedding_backend=config.embedding_backend,
        sentence_transformer_model=config.sentence_transformer_model,
        response_mode=config.response_mode,
        agent_backend=config.agent_backend,
        model_path=config.model_path if config.response_mode == "local-model" else None,
        local_model_max_new_tokens=config.local_model_max_new_tokens,
        cpu_only=config.cpu_only,
        router_confidence_threshold=config.router_confidence_threshold,
        query_expansion_mode=config.query_expansion_mode,
        rerank_backend=config.rerank_backend,
        cross_encoder_model=config.cross_encoder_model,
        cross_encoder_batch_size=config.cross_encoder_batch_size,
    )


def run_ablation(
    engine: RoutedAgentEngine,
    cases: list[dict[str, Any]],
    *,
    orchestration: str,
) -> list[dict[str, Any]]:
    review_loop = MultiAgentReviewLoop(
        router_confidence_threshold=engine.router_confidence_threshold
    )
    rows: list[dict[str, Any]] = []

    for case in cases:
        request = AgentRequest(
            query=str(case.get("query", "")),
            dialog_history=tuple(case.get("dialog_history", []) or []),
            debug=True,
        )
        if orchestration == "langgraph":
            router_decision, draft_response = engine.run_graph(request, mode="routed")
        else:
            router_decision, draft_response = engine.run(request, mode="routed")

        draft_response = _apply_draft_overrides(draft_response, case)
        review_result = review_loop.review(request, router_decision, draft_response)
        verdict = review_result.review_verdict
        final_response = review_result.final_response

        rows.append(
            {
                "id": case["id"],
                "orchestration": orchestration,
                "draft_overrides": {
                    "drop_citations": bool(case.get("drop_citations", False)),
                    "draft_answer_override": bool(case.get("draft_answer_override", "")),
                },
                "router_domain": router_decision.domain,
                "router_confidence": router_decision.confidence,
                "draft": {
                    "domain": draft_response.domain,
                    "citations_count": len(draft_response.citations),
                    "needs_clarification": draft_response.needs_clarification,
                    "used_tool": draft_response.used_tool,
                    "final_task_success": draft_response.final_task_success,
                    "answer_supported": verdict.draft_answer_supported,
                },
                "review": {
                    "status": verdict.status,
                    "unsupported_claim_detected": verdict.unsupported_claim_detected,
                    "override_applied": verdict.override_applied,
                    "needs_clarification": verdict.needs_clarification,
                    "final_answer_supported": verdict.final_answer_supported,
                    "final_task_success": final_response.final_task_success,
                    "used_tool": final_response.used_tool,
                },
                "review_added_value": (
                    not verdict.draft_answer_supported and verdict.final_answer_supported
                ),
                "trace_stages": [item.get("stage", "") for item in draft_response.debug_trace],
            }
        )

    return rows


def compute_metrics(rows: list[dict[str, Any]]) -> dict[str, float]:
    total = len(rows) if rows else 1
    unsupported_drafts = sum(
        1 for row in rows if not bool(row["draft"]["answer_supported"])
    )
    corrected_by_review = sum(1 for row in rows if bool(row["review_added_value"]))
    overrides = sum(1 for row in rows if bool(row["review"]["override_applied"]))
    unsupported_detected = sum(
        1 for row in rows if bool(row["review"]["unsupported_claim_detected"])
    )
    reviewed_supported = sum(
        1 for row in rows if bool(row["review"]["final_answer_supported"])
    )

    return {
        "case_count": float(len(rows)),
        "unsupported_draft_count": float(unsupported_drafts),
        "unsupported_draft_rate": unsupported_drafts / total,
        "unsupported_detected_count": float(unsupported_detected),
        "review_override_count": float(overrides),
        "review_corrected_unsupported_count": float(corrected_by_review),
        "reviewed_final_supported_rate": reviewed_supported / total,
    }


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Compare review-off draft behavior with review-on final behavior."
    )
    parser.add_argument("--runtime-config", default=str(DEFAULT_RUNTIME_CONFIG_PATH))
    parser.add_argument("--cases", default=str(DEFAULT_CASES))
    parser.add_argument(
        "--orchestration",
        default="langgraph",
        choices=["classic", "langgraph"],
    )
    parser.add_argument("--output-path", default=str(DEFAULT_OUTPUT_PATH))
    parser.add_argument("--metrics-out", default=str(DEFAULT_METRICS_PATH))
    args = parser.parse_args()

    engine = _build_engine(args)
    cases = load_jsonl(Path(args.cases))
    rows = run_ablation(engine, cases, orchestration=args.orchestration)
    metrics = compute_metrics(rows)
    write_jsonl(Path(args.output_path), rows)
    write_metrics_csv(Path(args.metrics_out), metrics)

    print("Review loop ablation finished.")
    for key, value in metrics.items():
        print(f"{key}: {value:.4f}")


if __name__ == "__main__":
    main()
