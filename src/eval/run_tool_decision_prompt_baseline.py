import argparse
import json
import re
from pathlib import Path
from typing import Any

import torch
from peft import PeftModel
from transformers import AutoModelForCausalLM, AutoTokenizer


BASE_MODEL_PATH = Path(r"C:\Users\haolin6\Desktop\new project\models\Qwen3-4B-Instruct-2507")
DEFAULT_CASES_PATH = Path(r"C:\Users\haolin6\Desktop\new project\data\eval\tool_decision_eval_v1.jsonl")
DEFAULT_OUTPUT_PATH = Path(r"C:\Users\haolin6\Desktop\new project\reports\tool_decision_prompt_only_base_predictions.jsonl")

SYSTEM_PROMPT = """你是一个对话系统的路由决策器，不负责直接回答用户内容。

你的任务是只根据：
1. 当前用户问题
2. 历史对话
3. 当前可用工具列表

判断：
- 是否需要调用工具
- 是否需要先澄清信息
- 如果需要调用工具，应该调用哪个工具

可用动作只有：
- no_tool
- retrieve_policy
- query_application_status
- query_loan_servicer_status
- handoff_human_support

请严格输出 JSON，不要输出解释性文字，不要使用 Markdown 代码块。

JSON schema:
{
  "predicted_need_tool": true,
  "predicted_need_clarification": false,
  "predicted_tool": "retrieve_policy",
  "notes": "short_reason"
}

规则：
- 如果不需要工具，predicted_tool 必须是空字符串 ""
- 如果需要工具，predicted_tool 必须是 4 个工具之一
- 如果用户只是要求总结、改写、解释已有内容，优先 no_tool
- 如果是一般政策、资格、流程问题，优先 retrieve_policy
- 如果是用户个人申请进度问题，优先 query_application_status
- 如果是用户个人还款/付款/贷款服务机构状态问题，优先 query_loan_servicer_status
- 如果是明确要求转人工、投诉、连续失败升级，优先 handoff_human_support
- 如果缺少执行查询所需的编号/账号信息，predicted_need_clarification 应为 true

detailed thinking off"""


def load_jsonl(path: Path) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    with path.open("r", encoding="utf-8") as handle:
        for line in handle:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows


def write_jsonl(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as handle:
        for row in rows:
            handle.write(json.dumps(row, ensure_ascii=False) + "\n")


def build_user_prompt(case: dict[str, Any]) -> str:
    history = case.get("dialog_history", [])
    history_block = "\n".join(f"- {item}" for item in history) if history else "- 无"
    tools_block = "\n".join(f"- {tool}" for tool in case.get("available_tools", []))
    return (
        f"样本ID: {case['id']}\n"
        f"当前用户问题:\n{case['query']}\n\n"
        f"历史对话:\n{history_block}\n\n"
        f"可用工具:\n{tools_block}\n\n"
        "请输出 JSON。"
    )


def generate_text(model, tokenizer, user_text: str, max_new_tokens: int) -> str:
    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": user_text},
    ]
    prompt_text = tokenizer.apply_chat_template(messages, tokenize=False, add_generation_prompt=True)
    inputs = tokenizer(prompt_text, return_tensors="pt")
    inputs = {key: value.to(model.device) for key, value in inputs.items()}

    with torch.no_grad():
        outputs = model.generate(
            **inputs,
            max_new_tokens=max_new_tokens,
            do_sample=False,
            temperature=None,
            top_p=None,
            pad_token_id=tokenizer.eos_token_id,
        )

    generated = outputs[0][inputs["input_ids"].shape[1] :]
    return tokenizer.decode(generated, skip_special_tokens=True).strip()


def extract_json_object(text: str) -> dict[str, Any]:
    cleaned = text.strip()
    cleaned = cleaned.replace("```json", "").replace("```", "").strip()

    try:
        return json.loads(cleaned)
    except json.JSONDecodeError:
        pass

    match = re.search(r"\{.*\}", cleaned, re.DOTALL)
    if not match:
        raise ValueError("No JSON object found in model output.")
    return json.loads(match.group(0))


def normalize_tool_name(value: str) -> str:
    text = (value or "").strip()
    aliases = {
        "no_tool": "",
        "none": "",
        "": "",
        "retrieve_policy": "retrieve_policy",
        "query_application_status": "query_application_status",
        "query_loan_servicer_status": "query_loan_servicer_status",
        "handoff_human_support": "handoff_human_support",
        "application_status": "query_application_status",
        "loan_servicer_status": "query_loan_servicer_status",
        "handoff": "handoff_human_support",
        "human_support": "handoff_human_support",
        "policy": "retrieve_policy",
    }
    return aliases.get(text, text)


def normalize_prediction(parsed: dict[str, Any], raw_text: str) -> dict[str, Any]:
    predicted_need_tool = bool(parsed.get("predicted_need_tool", False))
    predicted_need_clarification = bool(parsed.get("predicted_need_clarification", False))
    predicted_tool = normalize_tool_name(str(parsed.get("predicted_tool", "")))
    notes = str(parsed.get("notes", "")).strip()

    valid_tools = {
        "",
        "retrieve_policy",
        "query_application_status",
        "query_loan_servicer_status",
        "handoff_human_support",
    }
    if predicted_tool not in valid_tools:
        predicted_tool = ""
        predicted_need_tool = False
        notes = (notes + " | invalid_tool_name_fallback").strip(" |")

    if not predicted_need_tool:
        predicted_tool = ""

    if predicted_need_tool and predicted_tool == "":
        predicted_need_tool = False
        notes = (notes + " | missing_tool_fallback").strip(" |")

    return {
        "predicted_need_tool": predicted_need_tool,
        "predicted_need_clarification": predicted_need_clarification,
        "predicted_tool": predicted_tool,
        "predicted_action": predicted_tool if predicted_need_tool else "no_tool",
        "notes": notes or "prompt_only_router",
        "raw_model_output": raw_text,
    }


def load_model(model_path: Path, adapter_path: Path | None):
    tokenizer = AutoTokenizer.from_pretrained(model_path)
    model = AutoModelForCausalLM.from_pretrained(
        model_path,
        trust_remote_code=True,
        device_map="auto",
        torch_dtype="auto",
    )
    if adapter_path is not None:
        model = PeftModel.from_pretrained(model, adapter_path)
    model.eval()
    return model, tokenizer


def main() -> None:
    parser = argparse.ArgumentParser(description="Run prompt-only tool/no-tool routing on the eval set.")
    parser.add_argument("--model-path", default=str(BASE_MODEL_PATH))
    parser.add_argument("--adapter-path", default="", help="Optional LoRA adapter path.")
    parser.add_argument("--cases", default=str(DEFAULT_CASES_PATH))
    parser.add_argument("--output-path", default=str(DEFAULT_OUTPUT_PATH))
    parser.add_argument("--max-new-tokens", type=int, default=128)
    args = parser.parse_args()

    model_path = Path(args.model_path)
    adapter_path = Path(args.adapter_path) if args.adapter_path else None
    case_rows = load_jsonl(Path(args.cases))

    model, tokenizer = load_model(model_path, adapter_path)

    prediction_rows: list[dict[str, Any]] = []
    for case in case_rows:
        raw_text = generate_text(model, tokenizer, build_user_prompt(case), args.max_new_tokens)
        try:
            parsed = extract_json_object(raw_text)
            normalized = normalize_prediction(parsed, raw_text)
        except Exception as exc:  # noqa: BLE001
            normalized = {
                "predicted_need_tool": False,
                "predicted_need_clarification": False,
                "predicted_tool": "",
                "predicted_action": "no_tool",
                "notes": f"parse_error:{type(exc).__name__}",
                "raw_model_output": raw_text,
            }

        prediction_rows.append(
            {
                "id": case["id"],
                "predicted_need_tool": normalized["predicted_need_tool"],
                "predicted_need_clarification": normalized["predicted_need_clarification"],
                "predicted_tool": normalized["predicted_tool"],
                "predicted_action": normalized["predicted_action"],
                "notes": normalized["notes"],
                "raw_model_output": normalized["raw_model_output"],
            }
        )

    write_jsonl(Path(args.output_path), prediction_rows)
    print(Path(args.output_path))


if __name__ == "__main__":
    main()
