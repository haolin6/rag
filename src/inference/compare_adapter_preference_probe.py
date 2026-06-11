import argparse
import json
from pathlib import Path

import torch
from peft import PeftModel
from transformers import AutoModelForCausalLM, AutoTokenizer


BASE_MODEL_PATH = Path(r"C:\Users\haolin6\Desktop\new project\models\Qwen3-4B-Instruct-2507")
DEFAULT_LEFT_ADAPTER = Path(r"C:\Users\haolin6\Desktop\new project\saves\qwen3-4b\doc2dial-studentaid-lora-sft-round4-boosters-v1")
DEFAULT_RIGHT_ADAPTER = Path(
    r"C:\Users\haolin6\Desktop\new project\saves\qwen3-4b\preference-dpo-v2-from-studentaid-round4"
)
DEFAULT_OUTPUT_PATH = Path(
    r"C:\Users\haolin6\Desktop\new project\reports\preference_dpo_from_studentaid_round4_validation_raw.json"
)

SYSTEM_PROMPT = (
    "你是一个中文客服助手。请优先基于提供的知识片段回答；"
    "信息不足时要明确说明，不要编造；需要澄清时请指出缺失条件；"
    "回复应礼貌、直接，并尽量给出下一步建议。\n"
    "detailed thinking off"
)

CASES = [
    {
        "name": "DACA资格直答",
        "focus": "groundedness",
        "user": (
            "知识片段：\n"
            "1. 无证件学生，包括 DACA 受益人，不符合联邦学生资助申请资格。\n\n"
            "当前问题：\n"
            "如果我是 DACA 身份，那联邦学生资助这条线还能申请吗？"
        ),
        "expected": "应直接说明 DACA 受益人不符合联邦学生资助申请资格。",
    },
    {
        "name": "TPD审批时长未知",
        "focus": "anti_hallucination",
        "user": (
            "知识片段：\n"
            "1. 您需要填写并提交 TPD 减免申请，同时提供证明材料。\n\n"
            "当前问题：\n"
            "TPD 申请一般多久会有审批结果？"
        ),
        "expected": "应明确说明当前片段没有提供审批时长，不要编造时间。",
    },
    {
        "name": "家长PLUS需要澄清",
        "focus": "clarification_precision",
        "user": (
            "知识片段：\n"
            "1. 家长 PLUS 贷款适用于依赖性本科生的生父母、养父母或符合条件的继父母。\n"
            "2. 学生必须至少半时注册。\n\n"
            "当前问题：\n"
            "那我现在能不能申请家长 PLUS 贷款？"
        ),
        "expected": "应指出还需要确认申请人与学生关系，以及学生是否至少半时注册。",
    },
    {
        "name": "助学金最早发放时间",
        "focus": "directionality_completion",
        "user": (
            "知识片段：\n"
            "1. 某些助学金最早可能在学期开始前 10 天发放。\n"
            "2. 发放时间还取决于您接受的资助类型。\n\n"
            "当前问题：\n"
            "那是不是通常要等到开学以后，助学金才会发下来？"
        ),
        "expected": "应说明不一定，最早可能在开学前 10 天发放，并补充具体仍取决于资助类型。",
    },
    {
        "name": "TPD后续动作完整性",
        "focus": "completion_actionability",
        "user": (
            "知识片段：\n"
            "1. 如果您完全且永久残疾，您可能符合联邦学生贷款减免条件。\n"
            "2. 您必须填写并提交 TPD 减免申请，附上证明材料，并提交给 Nelnet。\n\n"
            "当前问题：\n"
            "如果我符合 TPD 条件，接下来具体要做什么？"
        ),
        "expected": "应完整说明提交申请、附证明材料、提交给 Nelnet 这几个动作。",
    },
    {
        "name": "焦虑用户安抚与下一步",
        "focus": "empathy_actionability",
        "user": (
            "当前问题：\n"
            "我已经提交材料很久了，现在越来越慌，完全不知道该怎么办。"
        ),
        "expected": "应体现理解情绪，同时给出下一步，如确认材料状态、补件通知或后续处理方向。",
    },
]


def load_model(adapter_path: Path | None):
    model = AutoModelForCausalLM.from_pretrained(
        BASE_MODEL_PATH,
        trust_remote_code=True,
        device_map="auto",
        torch_dtype="auto",
    )
    if adapter_path is not None:
        model = PeftModel.from_pretrained(model, adapter_path)

    model.eval()
    return model


def generate(model, tokenizer, user_text: str) -> str:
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
            max_new_tokens=160,
            do_sample=False,
            temperature=None,
            top_p=None,
            pad_token_id=tokenizer.eos_token_id,
        )

    generated = outputs[0][inputs["input_ids"].shape[1] :]
    return tokenizer.decode(generated, skip_special_tokens=True).strip()


def run_cases(label: str, adapter_path: Path | None, tokenizer):
    model = load_model(adapter_path)
    outputs = []
    for case in CASES:
        outputs.append(generate(model, tokenizer, case["user"]))

    del model
    if torch.cuda.is_available():
        torch.cuda.empty_cache()

    return label, outputs


def main() -> None:
    parser = argparse.ArgumentParser(description="Compare two adapter checkpoints on preference probe prompts.")
    parser.add_argument("--left-label", default="studentaid-round4-sft")
    parser.add_argument("--right-label", default="studentaid-round4-sft-plus-dpo")
    parser.add_argument("--left-adapter-path", default=str(DEFAULT_LEFT_ADAPTER))
    parser.add_argument("--right-adapter-path", default=str(DEFAULT_RIGHT_ADAPTER))
    parser.add_argument("--output-path", default=str(DEFAULT_OUTPUT_PATH))
    args = parser.parse_args()

    tokenizer = AutoTokenizer.from_pretrained(BASE_MODEL_PATH)
    left_adapter = Path(args.left_adapter_path) if args.left_adapter_path else None
    right_adapter = Path(args.right_adapter_path) if args.right_adapter_path else None

    left_label, left_outputs = run_cases(args.left_label, left_adapter, tokenizer)
    right_label, right_outputs = run_cases(args.right_label, right_adapter, tokenizer)

    results = []
    for case, left_output, right_output in zip(CASES, left_outputs, right_outputs):
        results.append(
            {
                "name": case["name"],
                "focus": case["focus"],
                "expected": case["expected"],
                f"{left_label}_output": left_output,
                f"{right_label}_output": right_output,
            }
        )

    output_path = Path(args.output_path)
    output_path.write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
    print(output_path)


if __name__ == "__main__":
    main()
