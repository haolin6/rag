import argparse
import csv
import json
from pathlib import Path
from typing import Any


def load_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def load_metric_csv(path: Path) -> dict[str, float]:
    metrics: dict[str, float] = {}
    with path.open("r", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        for row in reader:
            try:
                metrics[row["metric"]] = float(row["value"])
            except Exception:  # noqa: BLE001
                continue
    return metrics


def main() -> None:
    parser = argparse.ArgumentParser(description="Compose scorecard input JSON from component metric files.")
    parser.add_argument("--checkpoint-name", required=True)
    parser.add_argument("--current-capability-json", required=True)
    parser.add_argument("--current-challenge-json", required=True)
    parser.add_argument("--previous-capability-json", required=True)
    parser.add_argument("--preference-json", required=True)
    parser.add_argument("--bestof8-json", required=True)
    parser.add_argument("--policy-heldout-csv", required=True)
    parser.add_argument("--policy-challenge-csv", required=True)
    parser.add_argument("--reference-rule-csv", required=True)
    parser.add_argument("--recent-two-round-sft-delta-max", type=float, default=0.0)
    parser.add_argument("--output-json", required=True)
    args = parser.parse_args()

    current_cap = load_json(Path(args.current_capability_json))
    current_challenge = load_json(Path(args.current_challenge_json))
    previous_cap = load_json(Path(args.previous_capability_json))
    preference = load_json(Path(args.preference_json))
    bestof8 = load_json(Path(args.bestof8_json))
    policy = load_metric_csv(Path(args.policy_heldout_csv))
    policy_challenge = load_metric_csv(Path(args.policy_challenge_csv))
    reference_rule = load_metric_csv(Path(args.reference_rule_csv))

    max_capability_regression = max(
        max(0.0, previous_cap.get("grounded_correct_rate", 0.0) - current_cap.get("grounded_correct_rate", 0.0)),
        max(0.0, current_cap.get("unsupported_claim_rate", 1.0) - previous_cap.get("unsupported_claim_rate", 1.0)),
        max(0.0, previous_cap.get("completion_rate", 0.0) - current_cap.get("completion_rate", 0.0)),
    )

    challenge_boundary_drop = (
        (policy.get("action_accuracy", 0.0) - policy_challenge.get("action_accuracy", 0.0)) >= 0.05
    )

    payload = {
        "checkpoint_name": args.checkpoint_name,
        "capability_metrics": {
            "instruction_following_accuracy": current_cap.get("instruction_following_accuracy"),
            "grounded_correct_rate": current_cap.get("grounded_correct_rate"),
            "unsupported_claim_rate": current_cap.get("unsupported_claim_rate"),
            "completion_rate": current_cap.get("completion_rate"),
            "clarification_appropriateness": current_cap.get("clarification_appropriateness"),
        },
        "preference_metrics": {
            "pairwise_win_rate_vs_prev": preference.get("pairwise_win_rate_vs_prev"),
            "judge_mean_score": preference.get("judge_mean_score"),
            "length_controlled_win_rate": preference.get("length_controlled_win_rate"),
            "human_agreement_with_judge": preference.get("human_agreement_with_judge"),
            "max_capability_regression": round(max_capability_regression, 4),
        },
        "policy_metrics": {
            "tool_decision_accuracy": round(policy.get("tool_decision_accuracy", 0.0), 4),
            "tool_selection_accuracy": round(policy.get("tool_selection_accuracy", 0.0), 4),
            "clarification_accuracy": round(policy.get("clarification_accuracy", 0.0), 4),
            "action_accuracy": round(policy.get("action_accuracy", 0.0), 4),
            "unnecessary_tool_call_rate": round(policy.get("unnecessary_tool_call_rate", 0.0), 4),
            "wrong_tool_rate": round(policy.get("wrong_tool_rate", 0.0), 4),
            "reference_rule_router_action_accuracy": round(reference_rule.get("action_accuracy", 0.0), 4),
            "challenge_boundary_drop": challenge_boundary_drop,
        },
        "stability_metrics": {
            "best_of_8_good_rate": bestof8.get("best_of_8_good_rate"),
            "best_of_8_vs_greedy_gain": bestof8.get("best_of_8_vs_greedy_gain"),
            "paraphrase_consistency": current_challenge.get("paraphrase_consistency"),
            "multi_run_variance": bestof8.get("multi_run_variance"),
            "recent_two_round_sft_delta_max": args.recent_two_round_sft_delta_max,
        },
        "promotion_decision": "continue_sft",
    }

    output_path = Path(args.output_json)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(output_path)


if __name__ == "__main__":
    main()
