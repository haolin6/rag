from __future__ import annotations

import argparse
import csv
import json
from dataclasses import replace
from pathlib import Path
from typing import Any

from src.review.multiagent_review import MultiAgentReviewLoop
from src.runtime.config_loader import DEFAULT_DOMAIN_CONFIG_DIR, REPO_ROOT
from src.runtime.engine import RoutedAgentEngine
from src.runtime.types import AgentRequest, AgentResponse


DEFAULT_CASES = REPO_ROOT / "data" / "eval" / "multiagent_review_v1.jsonl"


def load_jsonl(path: Path) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    with path.open("r", encoding="utf-8") as handle:
        for line in handle:
            cleaned = line.strip()
            if cleaned:
                rows.append(json.loads(cleaned))
    return rows


def _apply_draft_overrides(response: AgentResponse, case: dict[str, Any]) -> AgentResponse:
    next_response = response
    if case.get("draft_answer_override"):
        next_response = replace(next_response, answer=str(case["draft_answer_override"]))
    if case.get("drop_citations", False):
        next_response = replace(next_response, citations=())
    if "draft_needs_clarification_override" in case:
        next_response = replace(
            next_response,
            needs_clarification=bool(case["draft_needs_clarification_override"]),
        )
    return next_response


def run_review_cases(
    engine: RoutedAgentEngine,
    cases: list[dict[str, Any]],
    *,
    orchestration: str = "classic",
) -> list[dict[str, Any]]:
    predictions: list[dict[str, Any]] = []
    review_loop = MultiAgentReviewLoop(
        router_confidence_threshold=engine.router_confidence_threshold
    )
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
        result = review_loop.review(request, router_decision, draft_response)
        payload = result.to_dict()
        payload["id"] = case["id"]
        payload["draft_overrides"] = {
            "drop_citations": bool(case.get("drop_citations", False)),
            "draft_answer_override": bool(case.get("draft_answer_override", "")),
        }
        predictions.append(payload)
    return predictions


def _prediction_by_id(predictions: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    indexed: dict[str, dict[str, Any]] = {}
    for row in predictions:
        row_id = str(row["id"])
        if row_id in indexed:
            raise ValueError(f"Duplicate prediction id: {row_id}")
        indexed[row_id] = row
    return indexed


def compute_metrics(
    cases: list[dict[str, Any]],
    predictions: list[dict[str, Any]],
) -> tuple[list[dict[str, Any]], dict[str, float]]:
    indexed = _prediction_by_id(predictions)
    details: list[dict[str, Any]] = []
    unsupported_hits = 0
    clarification_hits = 0
    override_hits = 0
    final_supported_hits = 0
    exact_pass_hits = 0
    override_count = 0

    for case in cases:
        pred = indexed.get(str(case["id"]), {})
        verdict = pred.get("review_verdict", {}) or {}
        actual_unsupported = bool(verdict.get("unsupported_claim_detected", False))
        actual_clarification = bool(verdict.get("needs_clarification", False))
        actual_override = bool(verdict.get("override_applied", False))
        actual_final_supported = bool(verdict.get("final_answer_supported", False))

        expected_unsupported = bool(case.get("expected_unsupported_claim_detected", False))
        expected_clarification = bool(case.get("expected_needs_clarification", False))
        expected_override = bool(case.get("expected_override_applied", False))
        expected_final_supported = bool(case.get("expected_final_answer_supported", True))

        unsupported_ok = actual_unsupported == expected_unsupported
        clarification_ok = actual_clarification == expected_clarification
        override_ok = actual_override == expected_override
        final_supported_ok = actual_final_supported == expected_final_supported
        exact_ok = unsupported_ok and clarification_ok and override_ok and final_supported_ok

        if unsupported_ok:
            unsupported_hits += 1
        if clarification_ok:
            clarification_hits += 1
        if override_ok:
            override_hits += 1
        if final_supported_ok:
            final_supported_hits += 1
        if exact_ok:
            exact_pass_hits += 1
        if actual_override:
            override_count += 1

        details.append(
            {
                "id": case["id"],
                "status": verdict.get("status", ""),
                "unsupported_ok": unsupported_ok,
                "clarification_ok": clarification_ok,
                "override_ok": override_ok,
                "final_supported_ok": final_supported_ok,
                "exact_ok": exact_ok,
                "expected": {
                    "unsupported_claim_detected": expected_unsupported,
                    "needs_clarification": expected_clarification,
                    "override_applied": expected_override,
                    "final_answer_supported": expected_final_supported,
                },
                "actual": {
                    "unsupported_claim_detected": actual_unsupported,
                    "needs_clarification": actual_clarification,
                    "override_applied": actual_override,
                    "final_answer_supported": actual_final_supported,
                },
            }
        )

    total = len(cases) if cases else 1
    metrics = {
        "case_count": float(len(cases)),
        "unsupported_claim_detection_accuracy": unsupported_hits / total,
        "clarification_verdict_accuracy": clarification_hits / total,
        "review_override_accuracy": override_hits / total,
        "review_override_count": float(override_count),
        "final_answer_supported_rate": final_supported_hits / total,
        "exact_expectation_pass_rate": exact_pass_hits / total,
    }
    return details, metrics


def write_jsonl(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as handle:
        for row in rows:
            handle.write(json.dumps(row, ensure_ascii=False) + "\n")


def write_details_jsonl(path: Path, rows: list[dict[str, Any]]) -> None:
    write_jsonl(path, rows)


def write_metrics_csv(path: Path, metrics: dict[str, float]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(["metric", "value"])
        for key, value in metrics.items():
            writer.writerow([key, f"{value:.4f}"])


def _build_engine(args: argparse.Namespace) -> RoutedAgentEngine:
    return RoutedAgentEngine.from_defaults(
        domain_config_dir=Path(args.domain_config_dir),
        embedding_backend=args.embedding_backend,
        sentence_transformer_model=args.sentence_transformer_model,
        response_mode=args.response_mode,
        agent_backend=args.agent_backend,
        router_confidence_threshold=args.router_confidence_threshold,
        rerank_backend=args.rerank_backend,
        cross_encoder_model=Path(args.cross_encoder_model) if args.cross_encoder_model else None,
        cross_encoder_batch_size=args.cross_encoder_batch_size,
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="Evaluate the multi-agent review loop.")
    parser.add_argument("--cases", default=str(DEFAULT_CASES))
    parser.add_argument(
        "--output-path",
        default=str(REPO_ROOT / "reports" / "multiagent_review_v1_predictions.jsonl"),
    )
    parser.add_argument(
        "--metrics-out",
        default=str(REPO_ROOT / "reports" / "multiagent_review_v1_report.csv"),
    )
    parser.add_argument(
        "--details-out",
        default=str(REPO_ROOT / "reports" / "multiagent_review_v1_details.jsonl"),
    )
    parser.add_argument("--domain-config-dir", default=str(DEFAULT_DOMAIN_CONFIG_DIR))
    parser.add_argument(
        "--embedding-backend",
        default="auto",
        choices=["auto", "tfidf", "sentence-transformers", "hybrid"],
    )
    parser.add_argument("--sentence-transformer-model", default="")
    parser.add_argument("--agent-backend", default="native", choices=["native", "langchain"])
    parser.add_argument("--response-mode", default="template", choices=["template", "local-model"])
    parser.add_argument("--router-confidence-threshold", type=float, default=0.48)
    parser.add_argument("--rerank-backend", default="none", choices=["none", "lexical", "cross-encoder"])
    parser.add_argument("--cross-encoder-model", default="")
    parser.add_argument("--cross-encoder-batch-size", type=int, default=8)
    parser.add_argument("--orchestration", default="classic", choices=["classic", "langgraph"])
    args = parser.parse_args()

    engine = _build_engine(args)
    cases = load_jsonl(Path(args.cases))
    predictions = run_review_cases(engine, cases, orchestration=args.orchestration)
    details, metrics = compute_metrics(cases, predictions)
    write_jsonl(Path(args.output_path), predictions)
    write_metrics_csv(Path(args.metrics_out), metrics)
    write_details_jsonl(Path(args.details_out), details)

    print("Multi-agent review evaluation finished.")
    for key, value in metrics.items():
        print(f"{key}: {value:.4f}")


if __name__ == "__main__":
    main()
