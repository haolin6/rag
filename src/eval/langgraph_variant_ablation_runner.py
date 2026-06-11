from __future__ import annotations

import argparse
import csv
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from src.eval.agent_dialogue_eval_runner import compute_metrics
from src.runtime.config_loader import DEFAULT_RUNTIME_CONFIG_PATH, REPO_ROOT, RuntimeConfig, load_runtime_config
from src.runtime.engine import RoutedAgentEngine
from src.runtime.types import AgentRequest


DEFAULT_CASES = REPO_ROOT / "data" / "eval" / "agent_dialogue_eval_v1.jsonl"
DEFAULT_OUTPUT_DIR = REPO_ROOT / "reports" / "langgraph_variant_ablation"


@dataclass(frozen=True)
class Variant:
    name: str
    orchestration: str
    review_loop: bool = False
    query_expansion_mode: str | None = None
    router_confidence_threshold: float | None = None


VARIANTS = {
    "classic": Variant(name="classic", orchestration="classic"),
    "langgraph_full": Variant(name="langgraph_full", orchestration="langgraph"),
    "langgraph_review": Variant(
        name="langgraph_review",
        orchestration="langgraph",
        review_loop=True,
    ),
    "langgraph_no_query_expansion": Variant(
        name="langgraph_no_query_expansion",
        orchestration="langgraph",
        query_expansion_mode="none",
    ),
    "langgraph_strict_router": Variant(
        name="langgraph_strict_router",
        orchestration="langgraph",
        router_confidence_threshold=0.70,
    ),
}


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


def _build_engine(config: RuntimeConfig, variant: Variant) -> RoutedAgentEngine:
    return RoutedAgentEngine.from_defaults(
        domain_config_dir=config.domain_config_dir,
        embedding_backend=config.embedding_backend,
        sentence_transformer_model=config.sentence_transformer_model,
        response_mode=config.response_mode,
        agent_backend=config.agent_backend,
        model_path=config.model_path if config.response_mode == "local-model" else None,
        local_model_max_new_tokens=config.local_model_max_new_tokens,
        cpu_only=config.cpu_only,
        router_confidence_threshold=variant.router_confidence_threshold
        if variant.router_confidence_threshold is not None
        else config.router_confidence_threshold,
        query_expansion_mode=variant.query_expansion_mode or config.query_expansion_mode,
        rerank_backend=config.rerank_backend,
        cross_encoder_model=config.cross_encoder_model,
        cross_encoder_batch_size=config.cross_encoder_batch_size,
    )


def _build_request(case: dict[str, Any]) -> AgentRequest:
    return AgentRequest(
        query=str(case.get("query", "")),
        dialog_history=tuple(case.get("dialog_history", []) or []),
        debug=True,
    )


def _run_variant(
    engine: RoutedAgentEngine,
    variant: Variant,
    cases: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    predictions: list[dict[str, Any]] = []
    for case in cases:
        request = _build_request(case)
        if variant.orchestration == "classic":
            router_decision, response = engine.run(request, mode="routed")
        elif variant.review_loop:
            result = engine.run_with_review_graph(request, mode="routed")
            router_decision = result.router_decision
            response = result.final_response
        else:
            router_decision, response = engine.run_graph(request, mode="routed")
        predictions.append(
            {
                "id": case["id"],
                "variant": variant.name,
                "predicted_domain": response.domain if response.domain == "fallback" else router_decision.domain,
                "predicted_confidence": router_decision.confidence,
                "answer": response.answer,
                "citations": [item.to_dict() for item in response.citations],
                "needs_clarification": response.needs_clarification,
                "used_tool": response.used_tool,
                "final_task_success": response.final_task_success,
                "trace_stages": [item.get("stage", "") for item in response.debug_trace],
            }
        )
    return predictions


def write_summary(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fieldnames = [
        "variant",
        "case_count",
        "domain_accuracy",
        "grounded_answer_rate",
        "citation_support_rate",
        "clarification_accuracy",
        "final_task_success_rate",
    ]
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        for row in rows:
            writer.writerow(
                {
                    key: f"{row[key]:.4f}" if isinstance(row.get(key), float) else row.get(key)
                    for key in fieldnames
                }
            )


def main() -> None:
    parser = argparse.ArgumentParser(description="Run graph-variant ablations over agent eval cases.")
    parser.add_argument("--runtime-config", default=str(DEFAULT_RUNTIME_CONFIG_PATH))
    parser.add_argument("--cases", default=str(DEFAULT_CASES))
    parser.add_argument("--output-dir", default=str(DEFAULT_OUTPUT_DIR))
    parser.add_argument(
        "--variants",
        nargs="*",
        default=list(VARIANTS),
        choices=sorted(VARIANTS),
    )
    args = parser.parse_args()

    config = load_runtime_config(Path(args.runtime_config))
    cases = load_jsonl(Path(args.cases))
    output_dir = Path(args.output_dir)
    summary_rows: list[dict[str, Any]] = []
    for variant_name in args.variants:
        variant = VARIANTS[variant_name]
        engine = _build_engine(config, variant)
        predictions = _run_variant(engine, variant, cases)
        _, metrics = compute_metrics(cases, predictions)
        prediction_path = output_dir / f"{variant.name}_predictions.jsonl"
        write_jsonl(prediction_path, predictions)
        summary_rows.append({"variant": variant.name, **metrics})

    summary_path = output_dir / "summary.csv"
    write_summary(summary_path, summary_rows)
    print("LangGraph variant ablation finished.")
    print(f"summary: {summary_path}")
    for row in summary_rows:
        print(
            f"{row['variant']}: domain_accuracy={row['domain_accuracy']:.4f}, "
            f"citation_support_rate={row['citation_support_rate']:.4f}, "
            f"final_task_success_rate={row['final_task_success_rate']:.4f}"
        )


if __name__ == "__main__":
    main()
