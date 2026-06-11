import argparse
import json
from pathlib import Path
from typing import Any


CAPABILITY_CONTINUE_SFT = {
    "grounded_correct_rate": 0.80,
    "unsupported_claim_rate": 0.12,
    "clarification_appropriateness": 0.75,
    "completion_rate": 0.75,
    "best_of_8_good_rate": 0.70,
}

ENTER_DPO_GATES = {
    "grounded_correct_rate": 0.80,
    "unsupported_claim_rate": 0.12,
    "clarification_appropriateness": 0.75,
    "completion_rate": 0.75,
    "best_of_8_good_rate": 0.70,
    "best_of_8_vs_greedy_gain": 0.15,
    "recent_two_round_sft_delta_max": 0.02,
}

EFFECTIVE_DPO_GATES = {
    "pairwise_win_rate_vs_prev": 0.58,
    "human_agreement_with_judge": 0.80,
    "max_capability_regression": 0.03,
}

TOOL_TRAINING_GATES = {
    "action_accuracy": 0.90,
    "clarification_accuracy": 0.85,
    "rule_router_gap": 0.05,
}

LIGHT_RL_GATES = {
    "action_accuracy": 0.93,
    "clarification_accuracy": 0.90,
    "human_agreement_with_judge": 0.80,
}


def load_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def dump_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")


def maybe(value: Any) -> float | None:
    if value is None:
        return None
    return float(value)


def compute_rule_gap(policy_metrics: dict[str, Any]) -> float | None:
    action_accuracy = maybe(policy_metrics.get("action_accuracy"))
    rule_router_action = maybe(policy_metrics.get("reference_rule_router_action_accuracy"))
    if action_accuracy is None or rule_router_action is None:
        return None
    return rule_router_action - action_accuracy


def collect_missing_metrics(scorecard: dict[str, Any]) -> list[str]:
    missing: list[str] = []
    for group_name in ("capability_metrics", "preference_metrics", "policy_metrics", "stability_metrics"):
        for key, value in scorecard.get(group_name, {}).items():
            if value is None:
                missing.append(f"{group_name}.{key}")
    return missing


def should_start_tool_training(policy_metrics: dict[str, Any]) -> tuple[bool, list[str]]:
    reasons: list[str] = []
    action_accuracy = maybe(policy_metrics.get("action_accuracy"))
    clarification_accuracy = maybe(policy_metrics.get("clarification_accuracy"))
    rule_gap = compute_rule_gap(policy_metrics)

    if action_accuracy is not None and action_accuracy < TOOL_TRAINING_GATES["action_accuracy"]:
        reasons.append(
            f"action_accuracy={action_accuracy:.4f} < {TOOL_TRAINING_GATES['action_accuracy']:.2f}"
        )
    if clarification_accuracy is not None and clarification_accuracy < TOOL_TRAINING_GATES["clarification_accuracy"]:
        reasons.append(
            f"clarification_accuracy={clarification_accuracy:.4f} < {TOOL_TRAINING_GATES['clarification_accuracy']:.2f}"
        )
    if rule_gap is not None and rule_gap > TOOL_TRAINING_GATES["rule_router_gap"]:
        reasons.append(
            f"rule_router_gap={rule_gap:.4f} > {TOOL_TRAINING_GATES['rule_router_gap']:.2f}"
        )
    return bool(reasons), reasons


def should_continue_sft(scorecard: dict[str, Any]) -> tuple[bool, list[str]]:
    reasons: list[str] = []
    capability = scorecard.get("capability_metrics", {})
    stability = scorecard.get("stability_metrics", {})

    grounded = maybe(capability.get("grounded_correct_rate"))
    unsupported = maybe(capability.get("unsupported_claim_rate"))
    clarification = maybe(capability.get("clarification_appropriateness"))
    completion = maybe(capability.get("completion_rate"))
    best_of_8 = maybe(stability.get("best_of_8_good_rate"))

    if grounded is not None and grounded < CAPABILITY_CONTINUE_SFT["grounded_correct_rate"]:
        reasons.append(
            f"grounded_correct_rate={grounded:.4f} < {CAPABILITY_CONTINUE_SFT['grounded_correct_rate']:.2f}"
        )
    if unsupported is not None and unsupported > CAPABILITY_CONTINUE_SFT["unsupported_claim_rate"]:
        reasons.append(
            f"unsupported_claim_rate={unsupported:.4f} > {CAPABILITY_CONTINUE_SFT['unsupported_claim_rate']:.2f}"
        )
    if clarification is not None and clarification < CAPABILITY_CONTINUE_SFT["clarification_appropriateness"]:
        reasons.append(
            f"clarification_appropriateness={clarification:.4f} < {CAPABILITY_CONTINUE_SFT['clarification_appropriateness']:.2f}"
        )
    if completion is not None and completion < CAPABILITY_CONTINUE_SFT["completion_rate"]:
        reasons.append(
            f"completion_rate={completion:.4f} < {CAPABILITY_CONTINUE_SFT['completion_rate']:.2f}"
        )
    if best_of_8 is not None and best_of_8 < CAPABILITY_CONTINUE_SFT["best_of_8_good_rate"]:
        reasons.append(
            f"best_of_8_good_rate={best_of_8:.4f} < {CAPABILITY_CONTINUE_SFT['best_of_8_good_rate']:.2f}"
        )

    return bool(reasons), reasons


def can_enter_dpo(scorecard: dict[str, Any]) -> tuple[bool, list[str]]:
    reasons: list[str] = []
    capability = scorecard.get("capability_metrics", {})
    stability = scorecard.get("stability_metrics", {})

    grounded = maybe(capability.get("grounded_correct_rate"))
    unsupported = maybe(capability.get("unsupported_claim_rate"))
    clarification = maybe(capability.get("clarification_appropriateness"))
    completion = maybe(capability.get("completion_rate"))
    best_of_8 = maybe(stability.get("best_of_8_good_rate"))
    gain = maybe(stability.get("best_of_8_vs_greedy_gain"))
    recent_sft = maybe(stability.get("recent_two_round_sft_delta_max"))

    required_fields = {
        "grounded_correct_rate": grounded,
        "unsupported_claim_rate": unsupported,
        "clarification_appropriateness": clarification,
        "completion_rate": completion,
        "best_of_8_good_rate": best_of_8,
        "best_of_8_vs_greedy_gain": gain,
        "recent_two_round_sft_delta_max": recent_sft,
    }
    missing = [key for key, value in required_fields.items() if value is None]
    if missing:
        return False, [f"missing metrics: {', '.join(missing)}"]

    if grounded < ENTER_DPO_GATES["grounded_correct_rate"]:
        reasons.append("grounded_correct_rate below gate")
    if unsupported > ENTER_DPO_GATES["unsupported_claim_rate"]:
        reasons.append("unsupported_claim_rate above gate")
    if clarification < ENTER_DPO_GATES["clarification_appropriateness"]:
        reasons.append("clarification_appropriateness below gate")
    if completion < ENTER_DPO_GATES["completion_rate"]:
        reasons.append("completion_rate below gate")
    if best_of_8 < ENTER_DPO_GATES["best_of_8_good_rate"]:
        reasons.append("best_of_8_good_rate below gate")
    if gain < ENTER_DPO_GATES["best_of_8_vs_greedy_gain"]:
        reasons.append("best_of_8_vs_greedy_gain below gate")
    if recent_sft >= ENTER_DPO_GATES["recent_two_round_sft_delta_max"]:
        reasons.append("recent_two_round_sft_delta_max not yet plateaued")

    return not reasons, reasons


def is_dpo_effective(scorecard: dict[str, Any]) -> tuple[bool, list[str]]:
    reasons: list[str] = []
    preference = scorecard.get("preference_metrics", {})
    pairwise = maybe(preference.get("pairwise_win_rate_vs_prev"))
    agreement = maybe(preference.get("human_agreement_with_judge"))
    max_regression = maybe(preference.get("max_capability_regression"))

    required_fields = {
        "pairwise_win_rate_vs_prev": pairwise,
        "human_agreement_with_judge": agreement,
        "max_capability_regression": max_regression,
    }
    missing = [key for key, value in required_fields.items() if value is None]
    if missing:
        return False, [f"missing metrics: {', '.join(missing)}"]

    if pairwise < EFFECTIVE_DPO_GATES["pairwise_win_rate_vs_prev"]:
        reasons.append("pairwise_win_rate_vs_prev below gate")
    if agreement < EFFECTIVE_DPO_GATES["human_agreement_with_judge"]:
        reasons.append("human_agreement_with_judge below gate")
    if max_regression > EFFECTIVE_DPO_GATES["max_capability_regression"]:
        reasons.append("max_capability_regression above gate")
    return not reasons, reasons


def eligible_for_light_rl(scorecard: dict[str, Any]) -> tuple[bool, list[str]]:
    reasons: list[str] = []
    policy = scorecard.get("policy_metrics", {})
    preference = scorecard.get("preference_metrics", {})
    action_accuracy = maybe(policy.get("action_accuracy"))
    clarification_accuracy = maybe(policy.get("clarification_accuracy"))
    agreement = maybe(preference.get("human_agreement_with_judge"))
    challenge_drop = scorecard.get("policy_metrics", {}).get("challenge_boundary_drop")

    required_missing = []
    if action_accuracy is None:
        required_missing.append("action_accuracy")
    if clarification_accuracy is None:
        required_missing.append("clarification_accuracy")
    if agreement is None:
        required_missing.append("human_agreement_with_judge")
    if challenge_drop is None:
        required_missing.append("challenge_boundary_drop")
    if required_missing:
        return False, [f"missing metrics: {', '.join(required_missing)}"]

    if action_accuracy < LIGHT_RL_GATES["action_accuracy"]:
        reasons.append("action_accuracy below light RL gate")
    if clarification_accuracy < LIGHT_RL_GATES["clarification_accuracy"]:
        reasons.append("clarification_accuracy below light RL gate")
    if agreement < LIGHT_RL_GATES["human_agreement_with_judge"]:
        reasons.append("human_agreement_with_judge below light RL gate")
    if not bool(challenge_drop):
        reasons.append("challenge_boundary_drop not observed")
    return not reasons, reasons


def decide_promotion(scorecard: dict[str, Any]) -> tuple[str, list[str]]:
    tool_flag, tool_reasons = should_start_tool_training(scorecard.get("policy_metrics", {}))
    if tool_flag:
        return "start_tool_training", tool_reasons

    continue_flag, continue_reasons = should_continue_sft(scorecard)
    if continue_flag:
        return "continue_sft", continue_reasons

    light_rl_flag, light_rl_reasons = eligible_for_light_rl(scorecard)
    if light_rl_flag:
        return "eligible_for_light_rl", light_rl_reasons

    dpo_effective, dpo_effective_reasons = is_dpo_effective(scorecard)
    if dpo_effective:
        return "expand_preference_only", dpo_effective_reasons or ["DPO passed current effect gates"]

    can_dpo, dpo_reasons = can_enter_dpo(scorecard)
    if can_dpo:
        return "enter_dpo", dpo_reasons or ["SFT passed DPO entry gates"]

    return "continue_sft", ["insufficient evidence to promote beyond SFT"]


def build_markdown(scorecard: dict[str, Any], missing_metrics: list[str], decision_reasons: list[str]) -> str:
    lines = [
        f"# Alignment Scorecard | {scorecard['checkpoint_name']}",
        "",
        f"- `promotion_decision`: `{scorecard['promotion_decision']}`",
        "",
        "## Capability Metrics",
    ]
    for key, value in scorecard["capability_metrics"].items():
        lines.append(f"- `{key}`: `{value}`")
    lines.extend(["", "## Preference Metrics"])
    for key, value in scorecard["preference_metrics"].items():
        lines.append(f"- `{key}`: `{value}`")
    lines.extend(["", "## Policy Metrics"])
    for key, value in scorecard["policy_metrics"].items():
        lines.append(f"- `{key}`: `{value}`")
    lines.extend(["", "## Stability Metrics"])
    for key, value in scorecard["stability_metrics"].items():
        lines.append(f"- `{key}`: `{value}`")
    lines.extend(["", "## Decision Reasons"])
    for reason in decision_reasons:
        lines.append(f"- {reason}")
    lines.extend(["", "## Missing Metrics"])
    if missing_metrics:
        for item in missing_metrics:
            lines.append(f"- `{item}`")
    else:
        lines.append("- None")
    return "\n".join(lines) + "\n"


def main() -> None:
    parser = argparse.ArgumentParser(description="Build alignment scorecard and promotion decision.")
    parser.add_argument("--input-json", required=True)
    parser.add_argument("--output-json", required=True)
    parser.add_argument("--output-md", required=True)
    args = parser.parse_args()

    scorecard = load_json(Path(args.input_json))
    missing_metrics = collect_missing_metrics(scorecard)
    decision, decision_reasons = decide_promotion(scorecard)
    scorecard["promotion_decision"] = decision

    dump_json(Path(args.output_json), scorecard)
    Path(args.output_md).write_text(
        build_markdown(scorecard, missing_metrics, decision_reasons),
        encoding="utf-8",
    )
    print(Path(args.output_json))
    print(Path(args.output_md))


if __name__ == "__main__":
    main()
