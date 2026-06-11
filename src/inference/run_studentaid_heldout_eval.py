import argparse
import json
from pathlib import Path

import torch
from peft import PeftModel
from transformers import AutoModelForCausalLM, AutoTokenizer


BASE_MODEL_PATH = Path(r"C:\Users\haolin6\Desktop\new project\models\Qwen3-4B-Instruct-2507")
DEFAULT_CASES_PATH = Path(r"C:\Users\haolin6\Desktop\new project\data\eval\studentaid_heldout_eval_v1.jsonl")

SYSTEM_PROMPT = (
    "你是一个中文客服助手。请严格基于提供的知识片段和对话上下文回答用户问题，"
    "不要编造政策细节；如果知识不足，就明确说明信息不足。\n"
    "detailed thinking off"
)


def load_jsonl(path: Path) -> list[dict]:
    rows = []
    with path.open("r", encoding="utf-8") as handle:
        for line in handle:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows


def build_user_prompt(case: dict) -> str:
    snippet_lines = []
    for idx, text in enumerate(case["knowledge_snippets"], start=1):
        snippet_lines.append(f"[知识片段{idx}]")
        snippet_lines.append(text)
        snippet_lines.append("")
    snippet_text = "\n".join(snippet_lines).rstrip()
    history_text = "\n".join(case.get("dialog_history", [])).strip()
    return (
        "请阅读以下知识片段和历史对话，并回答当前用户问题。\n\n"
        f"知识片段：\n{snippet_text}\n\n"
        f"历史对话：\n{history_text}\n\n"
        f"当前用户问题：\n{case['query']}"
    )


def generate(model, tokenizer, user_text: str, max_new_tokens: int) -> str:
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


def main() -> None:
    parser = argparse.ArgumentParser(description="Run one model on the studentaid held-out eval set.")
    parser.add_argument("--cases", default=str(DEFAULT_CASES_PATH))
    parser.add_argument("--adapter-path", default="")
    parser.add_argument("--output-path", required=True)
    parser.add_argument("--model-label", default="")
    parser.add_argument("--max-new-tokens", type=int, default=128)
    parser.add_argument("--limit", type=int, default=0)
    args = parser.parse_args()

    cases = load_jsonl(Path(args.cases))
    if args.limit > 0:
        cases = cases[: args.limit]

    tokenizer = AutoTokenizer.from_pretrained(BASE_MODEL_PATH)
    base_model = AutoModelForCausalLM.from_pretrained(
        BASE_MODEL_PATH,
        trust_remote_code=True,
        device_map="auto",
        torch_dtype="auto",
    )
    base_model.eval()

    model = base_model
    model_label = args.model_label.strip() or "base"
    if args.adapter_path.strip():
        adapter_path = Path(args.adapter_path)
        model = PeftModel.from_pretrained(base_model, adapter_path)
        model.eval()
        if not args.model_label.strip():
            model_label = adapter_path.name

    output_rows = []
    for case in cases:
        response = generate(model, tokenizer, build_user_prompt(case), args.max_new_tokens)
        output_rows.append(
            {
                "id": case["id"],
                "model_label": model_label,
                "category": case["category"],
                "difficulty": case["difficulty"],
                "query": case["query"],
                "reference_answer": case["reference_answer"],
                "response_text": response,
            }
        )

    output_path = Path(args.output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", encoding="utf-8") as handle:
        for row in output_rows:
            handle.write(json.dumps(row, ensure_ascii=False) + "\n")
    print(output_path)


if __name__ == "__main__":
    main()
