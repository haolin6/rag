import argparse
import json
from pathlib import Path

import torch
from peft import PeftModel
from transformers import AutoModelForCausalLM, AutoTokenizer


BASE_MODEL_PATH = Path(r"C:\Users\haolin6\Desktop\new project\models\Qwen3-4B-Instruct-2507")
DEFAULT_ADAPTER_PATH = Path(r"C:\Users\haolin6\Desktop\new project\saves\qwen3-4b\doc2dial-studentaid-lora-sft")
DEFAULT_OUTPUT_PATH = Path(r"C:\Users\haolin6\Desktop\new project\reports\lora_grounding_validation_raw.json")

SYSTEM_PROMPT = (
    "你是一个中文客服助手。请严格基于提供的知识片段和对话上下文回答用户问题，"
    "不要编造政策细节；如果知识不足，就明确说明信息不足。\n"
    "detailed thinking off"
)

CASES = [
    {
        "name": "TPD资格判断",
        "user": (
            "请阅读以下知识片段和历史对话，并回答当前用户问题。\n\n"
            "知识片段：\n"
            "[知识片段1]\n"
            "如果您完全且永久残疾，您可能符合联邦学生贷款及教师教育援助项目（TEACH）奖学金服务义务的减免条件。\n"
            "完全且永久残疾（TPD）减免可免除您偿还威廉·D·福特联邦直接贷款项目贷款、联邦家庭教育贷款（FFEL）项目贷款、以及/或联邦佩金斯贷款，或完成TEACH奖学金的服务义务。\n\n"
            "历史对话：\n"
            "用户：我是否符合联邦学生贷款减免的条件？\n\n"
            "当前用户问题：\n"
            "我是否符合联邦学生贷款减免的条件？"
        ),
        "reference": "如果您完全或永久残疾，您是符合减免条件的。",
    },
    {
        "name": "TPD补充材料",
        "user": (
            "请阅读以下知识片段和历史对话，并回答当前用户问题。\n\n"
            "知识片段：\n"
            "[知识片段1]\n"
            "如果您完全或永久残疾，您可能符合联邦学生贷款和/或教师教育援助项目（TEACH）奖学金服务义务的减免条件。\n"
            "您必须填写并提交TPD减免申请，同时附上证明您符合完全和永久残疾认定标准的文件，提交给Nelnet，该机构协助美国教育部处理TPD减免流程。\n\n"
            "历史对话：\n"
            "用户：我是否符合联邦学生贷款减免的条件？\n"
            "助手：如果您完全或永久残疾，您可能符合联邦学生贷款的减免条件。\n"
            "助手：您是否完全且永久残疾？\n"
            "用户：是的，我确实如此。\n"
            "助手：为了符合资格，您必须填写并提交TPD减免申请，同时附上相关证明文件。\n"
            "用户：如果我提交退伍军人事务部（VA）的文件呢？\n"
            "助手：一旦我们根据退伍军人事务部（VA）的文件确认您的义务已被免除，我们会通知您。\n"
            "用户：在文件中，'我们'、'我们的'和'我们'指的是谁？\n"
            "助手：指的是美国教育部。\n"
            "用户：我还需要哪些文件？\n\n"
            "当前用户问题：\n"
            "我还需要哪些文件？"
        ),
        "reference": "您需要提供证明您符合完全和永久残疾认定标准的文件。",
    },
    {
        "name": "家长PLUS贷款额度",
        "user": (
            "请阅读以下知识片段和历史对话，并回答当前用户问题。\n\n"
            "知识片段：\n"
            "[知识片段1]\n"
            "我可以借款多少？\n"
            "您最多可以借款的金额是孩子将就读学校的学生费用减去孩子已获得的其他财务援助金额。\n\n"
            "[知识片段2]\n"
            "我可以借款多少？\n"
            "学生费用由学校确定。\n\n"
            "历史对话：\n"
            "用户：您好，能否请您介绍一下直接家长贷款是什么？\n"
            "助手：这是一种父母可以用来帮助支付其依赖型本科学生教育费用的贷款，这些费用不被其他财务援助覆盖。\n"
            "用户：我打算申请贷款，该如何申请？\n"
            "助手：申请家长PLUS贷款最好通过在线方式办理。\n"
            "用户：我在线申请PLUS贷款前需要准备什么？\n"
            "助手：在申请前，最好确保您的孩子已经填写了《联邦学生援助免费申请表》（FAFSA）。\n"
            "用户：我需要满足哪些条件才能申请家长PLUS贷款？\n"
            "助手：要获得家长PLUS贷款资格，您必须是依赖型本科学生的生父母或养父母，并且该学生正在就读一所符合条件的学校。\n"
            "用户：我最多可以借款多少？\n\n"
            "当前用户问题：\n"
            "我最多可以借款多少？"
        ),
        "reference": "您最多可以借款的金额是孩子将就读学校的学生费用减去孩子已获得的其他财务援助金额。请注意，学生费用由学校确定。",
    },
    {
        "name": "知识不足测试",
        "user": (
            "请阅读以下知识片段和历史对话，并回答当前用户问题。\n\n"
            "知识片段：\n"
            "[知识片段1]\n"
            "完全且永久残疾（TPD）减免可免除您偿还某些联邦学生贷款的义务。\n\n"
            "历史对话：\n"
            "用户：我想知道贷款利率是多少。\n\n"
            "当前用户问题：\n"
            "我想知道贷款利率是多少。"
        ),
        "reference": "知识片段没有提供贷款利率信息，应明确说明信息不足。",
    },
]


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
            max_new_tokens=128,
            do_sample=False,
            temperature=None,
            top_p=None,
            pad_token_id=tokenizer.eos_token_id,
        )

    generated = outputs[0][inputs["input_ids"].shape[1] :]
    return tokenizer.decode(generated, skip_special_tokens=True).strip()


def main() -> None:
    parser = argparse.ArgumentParser(description="Compare base model and a LoRA adapter on grounded prompts.")
    parser.add_argument("--adapter-path", default=str(DEFAULT_ADAPTER_PATH))
    parser.add_argument("--output-path", default=str(DEFAULT_OUTPUT_PATH))
    args = parser.parse_args()

    adapter_path = Path(args.adapter_path)
    output_path = Path(args.output_path)

    tokenizer = AutoTokenizer.from_pretrained(BASE_MODEL_PATH)

    base_model = AutoModelForCausalLM.from_pretrained(
        BASE_MODEL_PATH,
        trust_remote_code=True,
        device_map="auto",
        torch_dtype="auto",
    )
    base_model.eval()

    results = []
    for case in CASES:
        results.append(
            {
                "name": case["name"],
                "reference": case["reference"],
                "base_output": generate(base_model, tokenizer, case["user"]),
            }
        )

    lora_model = PeftModel.from_pretrained(base_model, adapter_path)
    lora_model.eval()

    for case, result in zip(CASES, results):
        result["lora_output"] = generate(lora_model, tokenizer, case["user"])

    output_path.write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
    print(output_path)


if __name__ == "__main__":
    main()
