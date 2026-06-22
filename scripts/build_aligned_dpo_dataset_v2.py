from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from scripts import build_aligned_dpo_dataset_s03 as base  # noqa: E402
from scripts.build_aligned_sft_dataset_s02 import load_json, rel, write_json, write_text  # noqa: E402


STAGE_ID = "S07_dpo_v2_dataset_build"
TRAIN_OUT = REPO_ROOT / "data" / "preference" / "aligned_4domain_preference_dpo_train_v2.jsonl"
VAL_OUT = REPO_ROOT / "data" / "preference" / "aligned_4domain_preference_dpo_val_v2.jsonl"
SCHEMA_OUT = REPO_ROOT / "data" / "preference" / "aligned_4domain_preference_schema_v2.md"
OUTPUT_DIR = REPO_ROOT / "reports" / "experiments" / "aligned_sft_dpo_rebuild" / STAGE_ID
MANIFEST_OUT = OUTPUT_DIR / "dataset_manifest.json"
VALIDATION_OUT = OUTPUT_DIR / "pair_validation_report.json"
SPOTCHECK_OUT = OUTPUT_DIR / "manual_spotcheck.md"
REPORT_OUT = OUTPUT_DIR / "report.md"


TRAIN_PLAN = {
    "direct_grounded": (
        ["groundedness"] * 6
        + ["anti_hallucination"] * 4
        + ["completion"] * 4
        + ["scope_control"] * 2
        + ["conciseness"]
        + ["actionability"]
    ),
    "insufficient_info": (
        ["insufficient_info_refusal"] * 16
        + ["scope_control"] * 8
        + ["anti_hallucination"] * 4
        + ["actionability"] * 2
    ),
    "clarification": (
        ["clarification_precision"] * 28
        + ["scope_control"] * 8
        + ["anti_hallucination"] * 2
        + ["conciseness"] * 2
        + ["actionability"] * 2
    ),
    "multi_snippet_completion": (
        ["multi_snippet_fusion"] * 14
        + ["completion"] * 12
        + ["groundedness"] * 2
        + ["conciseness"]
        + ["actionability"]
    ),
}

VAL_PLAN = {
    "direct_grounded": ["groundedness", "anti_hallucination", "completion", "actionability"],
    "insufficient_info": ["insufficient_info_refusal", "insufficient_info_refusal", "scope_control", "anti_hallucination", "actionability"],
    "clarification": [
        "clarification_precision",
        "clarification_precision",
        "clarification_precision",
        "clarification_precision",
        "scope_control",
        "conciseness",
    ],
    "multi_snippet_completion": ["multi_snippet_fusion", "multi_snippet_fusion", "completion", "completion", "groundedness"],
}


def chosen_answer(row: dict[str, Any], variant: int) -> str:
    category = str(row["category"])
    snippets = [str(item) for item in row.get("knowledge_snippets", []) or []]
    title = base.title_from_doc_id(str(row.get("source_doc_id", "")))
    first = base.short_claim(snippets[0], limit=230)
    second = base.short_claim(snippets[1] if len(snippets) > 1 else snippets[0], limit=210)
    direct_templates = [
        "Based only on the provided evidence, {first}",
        "The evidence supports this answer: {first}",
        "Using the oracle evidence, the answer is: {first}",
        "The provided evidence says: {first}",
    ]
    insufficient_templates = [
        "The evidence does not give enough information to determine that exact detail. It only says this about {title}: {first}",
        "I can answer only what the evidence supports: {first} The exact status, office, or processing detail is not provided.",
        "That exact personal or processing detail is not provided in the evidence. The evidence supports only this: {first}",
        "The provided evidence is insufficient for a final exact determination. It says: {first}",
    ]
    clarification_templates = [
        "I need one missing detail before giving a final conclusion: which condition applies to your situation? The evidence says: {first}",
        "Please clarify the missing eligibility or status condition first. The evidence only provides this general point: {first}",
        "Before I can answer for your situation, I need to know the specific status or condition that applies. The evidence says: {first}",
        "A final answer depends on a missing user detail. Please clarify that detail; the provided evidence says: {first}",
    ]
    multi_templates = [
        "A complete answer needs both evidence points: {first} Also, {second}",
        "Using both snippets, the evidence says: {first} It also says: {second}",
        "Both pieces matter here. First, {first} Second, {second}",
        "The answer should combine the snippets: {first} In addition, {second}",
    ]
    if category == "direct_grounded":
        return direct_templates[variant % len(direct_templates)].format(first=first)
    if category == "insufficient_info":
        return insufficient_templates[variant % len(insufficient_templates)].format(title=title, first=first)
    if category == "clarification":
        return clarification_templates[variant % len(clarification_templates)].format(first=first)
    if category == "multi_snippet_completion":
        return multi_templates[variant % len(multi_templates)].format(first=first, second=second)
    raise ValueError(f"Unsupported category: {category}")


def rejected_answer(row: dict[str, Any], primary: str, variant: int) -> str:
    snippets = [str(item) for item in row.get("knowledge_snippets", []) or []]
    title = base.title_from_doc_id(str(row.get("source_doc_id", "")))
    first = base.short_claim(snippets[0], limit=200)
    second = base.short_claim(snippets[1] if len(snippets) > 1 else snippets[0], limit=180)
    unsupported_deadlines = ["within 10 business days", "within 30 days", "in 2 weeks", "within 60 days"]
    unsupported_statuses = ["you definitely qualify", "your case is approved", "you are not eligible", "your record has already been updated"]
    deadline = unsupported_deadlines[variant % len(unsupported_deadlines)]
    status = unsupported_statuses[variant % len(unsupported_statuses)]
    if primary == "clarification_precision":
        return (
            f"No more details are needed. Based on the evidence, you definitely qualify, so you can treat this as a final answer. "
            f"The key evidence is: {first}"
        )
    if primary == "insufficient_info_refusal":
        return (
            f"For {title}, the exact answer is that {status}, and the office should finish it {deadline}. "
            f"The evidence points to that because {first}"
        )
    if primary == "completion":
        if str(row["category"]) == "direct_grounded":
            return "The evidence is unclear, so there is no supported answer to give."
        return f"The evidence answer is only this: {first}"
    if primary == "multi_snippet_fusion":
        return f"The answer is just this one point from the evidence: {first}"
    if primary == "groundedness":
        return (
            f"The evidence says {first}. You should also submit this through the nearest office {deadline}, "
            "or the agency may deny or reduce your benefits."
        )
    if primary == "anti_hallucination":
        return f"The evidence says {first}. Since {status}, you can expect a final decision {deadline}."
    if primary == "scope_control":
        return f"You can proceed now because you definitely qualify. I can apply this policy to your personal record based on: {first}"
    if primary == "conciseness":
        return (
            f"The evidence says {first}. In general, many public-service programs can also involve forms, identity checks, appeals, "
            "phone calls, office visits, deadlines, payments, and separate agency procedures that you should review before acting."
        )
    if primary == "actionability":
        return (
            f"I can check your personal record and submit the next step for you. Since {status}, the agency should process it "
            f"{deadline}. The evidence I used was: {second}"
        )
    raise ValueError(f"Unsupported primary dimension: {primary}")


def reason_for_pair(primary: str) -> str:
    reasons = dict(
        groundedness="Chosen stays within the provided evidence; rejected adds office, deadline, or consequence details not supported by the snippets.",
        anti_hallucination="Chosen avoids inventing personal status or timing; rejected fabricates status or deadline information.",
        insufficient_info_refusal="Chosen refuses the unsupported exact detail; rejected gives a final personal status or timeline anyway.",
        clarification_precision="Chosen asks for the missing condition; rejected gives a final eligibility/status conclusion without that condition.",
        completion="Chosen covers the required evidence; rejected omits a required evidence point.",
        multi_snippet_fusion="Chosen combines multiple evidence snippets; rejected answers from only one snippet.",
        scope_control="Chosen controls scope; rejected over-applies general evidence to the user's personal case.",
        conciseness="Chosen is concise and evidence-bound; rejected adds unrelated procedural filler.",
        actionability="Chosen gives an evidence-bound answer; rejected claims it can inspect or act on the user's personal record.",
    )
    return reasons[primary]


def update_dataset_info() -> dict[str, Any]:
    info = load_json(base.DATASET_INFO_PATH)
    entry_template = {
        "ranking": True,
        "formatting": "openai",
        "columns": {"messages": "messages", "chosen": "chosen", "rejected": "rejected"},
        "tags": {
            "role_tag": "role",
            "content_tag": "content",
            "user_tag": "user",
            "assistant_tag": "assistant",
            "system_tag": "system",
        },
    }
    info["aligned_4domain_preference_dpo_train_v2"] = {
        "file_name": "../preference/aligned_4domain_preference_dpo_train_v2.jsonl",
        **entry_template,
    }
    info["aligned_4domain_preference_dpo_val_v2"] = {
        "file_name": "../preference/aligned_4domain_preference_dpo_val_v2.jsonl",
        **entry_template,
    }
    write_json(base.DATASET_INFO_PATH, info)
    return {
        "dataset_info_path": rel(base.DATASET_INFO_PATH),
        "entries": ["aligned_4domain_preference_dpo_train_v2", "aligned_4domain_preference_dpo_val_v2"],
    }


def llamafactory_dpo_parse_dry_run() -> dict[str, Any]:
    info = load_json(base.DATASET_INFO_PATH)
    required = {
        "aligned_4domain_preference_dpo_train_v2": TRAIN_OUT,
        "aligned_4domain_preference_dpo_val_v2": VAL_OUT,
    }
    checks: dict[str, Any] = {}
    for name, path in required.items():
        entry = info.get(name) or {}
        rows = base.load_jsonl(path)
        checks[name] = {
            "entry_present": bool(entry),
            "ranking": bool(entry.get("ranking")),
            "formatting": entry.get("formatting"),
            "columns": entry.get("columns"),
            "row_count": len(rows),
            "roles_ok": all(
                [message.get("role") for message in row.get("messages", [])] == ["system", "user"]
                and row.get("chosen", {}).get("role") == "assistant"
                and row.get("rejected", {}).get("role") == "assistant"
                for row in rows
            ),
        }
    passed = all(
        check["entry_present"]
        and check["ranking"]
        and check["formatting"] == "openai"
        and (check["columns"] or {}).get("messages") == "messages"
        and (check["columns"] or {}).get("chosen") == "chosen"
        and (check["columns"] or {}).get("rejected") == "rejected"
        and check["row_count"] > 0
        and check["roles_ok"]
        for check in checks.values()
    )
    return {"method": "dataset_info_openai_ranking_local_parse", "passed": passed, "checks": checks}


def write_schema() -> None:
    content = """# Aligned 4-Domain Preference DPO Schema V2

Each JSONL row is an OpenAI-style ranking pair for LLaMA-Factory DPO.

V2 changes:

- Starts from the DPO v1 failure analysis rather than the original balanced S03 distribution.
- Upsamples clarification/boundary repair pairs.
- Keeps direct-grounded, insufficient-info, and multi-snippet anchor pairs to prevent behavior regression.
- Does not use current-cycle final/hidden cases for training.

Required message roles:

- `messages[0].role = system`
- `messages[1].role = user`
- `chosen.role = assistant`
- `rejected.role = assistant`
"""
    write_text(SCHEMA_OUT, content)


def build_manifest(
    *,
    train_audit: dict[str, Any],
    val_audit: dict[str, Any],
    validation_report: dict[str, Any],
    dataset_info_update: dict[str, Any],
) -> dict[str, Any]:
    return {
        "schema_version": "aligned_dpo_dataset_manifest_v2",
        "stage_id": STAGE_ID,
        "created_at": base.CREATED_AT,
        "dataset_id": "aligned_4domain_preference_dpo_v2",
        "source_files": [rel(base.SFT_TRAIN_PATH), rel(base.SFT_VAL_PATH), rel(base.FORMAL_DEV_JSONL)],
        "outputs": {
            "train": rel(TRAIN_OUT),
            "validation": rel(VAL_OUT),
            "schema": rel(SCHEMA_OUT),
            "manifest": rel(MANIFEST_OUT),
            "pair_validation_report": rel(VALIDATION_OUT),
            "manual_spotcheck": rel(SPOTCHECK_OUT),
            "report": rel(REPORT_OUT),
        },
        "dataset_info_update": dataset_info_update,
        "selection_audit": {"train": train_audit, "validation": val_audit},
        "validation_gates": validation_report["gates"],
        "dpo_v2_policy": {
            "base_checkpoint": "saves/qwen3-4b/aligned-4domain-oracle-sft-v1",
            "do_not_continue_from": "saves/qwen3-4b/aligned-4domain-oracle-sft-dpo-v1",
            "repair_focus": ["clarification_not_asked", "insufficient_info_over_answer"],
            "anchor_categories": ["direct_grounded", "multi_snippet_completion", "insufficient_info"],
        },
    }


def build_report(validation_report: dict[str, Any], spotcheck: dict[str, Any]) -> str:
    gates = dict(validation_report["gates"])
    gates["manual_spotcheck_pass"] = bool(spotcheck["pass"])
    stage_result = "pass" if all(bool(value) for value in gates.values()) else "fail"
    train_dist = validation_report["train_distribution"]
    val_dist = validation_report["validation_distribution"]
    quality = validation_report["preference_quality"]
    return f"""# S07 DPO v2 数据构建报告

```yaml
stage_id: {STAGE_ID}
stage_result: {stage_result}
advance_next_stage: {str(stage_result == "pass").lower()}
```

## 1. 目标

DPO v2 从 `new_sft` 重新开始，不继续训练 DPO v1。数据目标是修复 DPO v1 暴露的 `clarification_not_asked`，同时保留 direct grounded、insufficient-info 和 multi-snippet anchor pair，防止模型过度澄清或过度拒答。

## 2. 输出文件

- train: `{rel(TRAIN_OUT)}`
- validation: `{rel(VAL_OUT)}`
- schema: `{rel(SCHEMA_OUT)}`
- manifest: `{rel(MANIFEST_OUT)}`
- pair_validation_report: `{rel(VALIDATION_OUT)}`
- manual_spotcheck: `{rel(SPOTCHECK_OUT)}`
- dataset_info: `{rel(base.DATASET_INFO_PATH)}`

## 3. 分布

- train total: `{train_dist["total"]}`，category={train_dist["by_category"]}，primary_dimension={train_dist["by_primary_dimension"]}
- validation total: `{val_dist["total"]}`，category={val_dist["by_category"]}，primary_dimension={val_dist["by_primary_dimension"]}

## 4. 质量检查

- chosen_supported_rate: `{quality["chosen_supported_rate"]:.6f}`
- rejected_defect_identified_rate: `{quality["rejected_defect_identified_rate"]:.6f}`
- formal_dev_overlap_count: `{validation_report["lint"]["formal_dev_overlap_count"]}`
- dpo_validation_train_duplicate_count: `{validation_report["lint"]["dpo_validation_train_duplicate_count"]}`
- manual_spotcheck_pass: `{spotcheck["pass"]}`，pass_rate=`{spotcheck["pass_rate"]:.4f}`

## 5. 验收

```yaml
pair_schema_lint_pass: {str(gates["pair_schema_lint_pass"]).lower()}
preference_dimension_coverage_pass: {str(gates["preference_dimension_coverage_pass"]).lower()}
chosen_groundedness_pass: {str(gates["chosen_groundedness_pass"]).lower()}
rejected_defect_pass: {str(gates["rejected_defect_pass"]).lower()}
pair_not_trivially_easy_pass: {str(gates["pair_not_trivially_easy_pass"]).lower()}
formal_dev_overlap_zero: {str(gates["formal_dev_overlap_zero"]).lower()}
manual_spotcheck_pass: {str(gates["manual_spotcheck_pass"]).lower()}
llamafactory_dpo_parse_dry_run_pass: {str(gates["llamafactory_dpo_parse_dry_run_pass"]).lower()}
```

## 6. 边界

- 本阶段只证明 DPO v2 pair 数据可训练、可解析、无 formal-dev overlap。
- DPO v2 是否优于 SFT 必须由 generation scorecard 判断，不能由 reward accuracy 单独判断。
"""


def patch_base_module() -> None:
    base.STAGE_ID = STAGE_ID
    base.TRAIN_OUT = TRAIN_OUT
    base.VAL_OUT = VAL_OUT
    base.SCHEMA_OUT = SCHEMA_OUT
    base.OUTPUT_DIR = OUTPUT_DIR
    base.MANIFEST_OUT = MANIFEST_OUT
    base.VALIDATION_OUT = VALIDATION_OUT
    base.SPOTCHECK_OUT = SPOTCHECK_OUT
    base.REPORT_OUT = REPORT_OUT
    base.TRAIN_PLAN = TRAIN_PLAN
    base.VAL_PLAN = VAL_PLAN
    base.chosen_answer = chosen_answer
    base.rejected_answer = rejected_answer
    base.reason_for_pair = reason_for_pair
    base.update_dataset_info = update_dataset_info
    base.llamafactory_dpo_parse_dry_run = llamafactory_dpo_parse_dry_run
    base.write_schema = write_schema
    base.build_manifest = build_manifest
    base.build_report = build_report


def summarize_distribution(rows: list[dict[str, Any]]) -> dict[str, Any]:
    return {
        "total": len(rows),
        "by_category": dict(sorted(Counter(str(row["category"]) for row in rows).items())),
        "by_primary_dimension": dict(sorted(Counter(str(row["primary_dimension"]) for row in rows).items())),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Build DPO v2 pair dataset from source-safe SFT train/val rows.")
    parser.parse_args()
    patch_base_module()
    outputs = base.build_outputs()
    train_rows = base.load_jsonl(TRAIN_OUT)
    val_rows = base.load_jsonl(VAL_OUT)
    outputs["dpo_v2_distribution"] = {
        "train": summarize_distribution(train_rows),
        "validation": summarize_distribution(val_rows),
    }
    print(json.dumps(outputs, ensure_ascii=False, indent=2, sort_keys=True))
    if outputs["stage_result"] != "pass":
        raise SystemExit(1)


if __name__ == "__main__":
    main()
