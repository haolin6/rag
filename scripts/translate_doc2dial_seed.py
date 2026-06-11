import argparse
import json
from pathlib import Path
from typing import Any

import torch
from transformers import AutoModelForCausalLM, AutoTokenizer


def load_jsonl(path: Path) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    with path.open("r", encoding="utf-8") as handle:
        for line in handle:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows


def append_jsonl(path: Path, row: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(row, ensure_ascii=False) + "\n")


def load_existing_ids(path: Path, id_field: str) -> set[str]:
    if not path.exists():
        return set()
    existing = set()
    for row in load_jsonl(path):
        if id_field in row:
            existing.add(str(row[id_field]))
    return existing


def clean_generation(text: str) -> str:
    text = text.strip()
    if text.startswith("```"):
        text = text.strip("`").strip()
    if text.lower().startswith("json"):
        text = text[4:].strip()
    return text


def extract_json_object(text: str) -> dict[str, Any]:
    start = text.find("{")
    end = text.rfind("}")
    if start == -1 or end == -1 or end <= start:
        raise ValueError("Model output does not contain a JSON object.")
    payload = text[start : end + 1]
    return json.loads(payload)


class LocalTranslator:
    def __init__(self, model_path: str) -> None:
        self.tokenizer = AutoTokenizer.from_pretrained(model_path)
        self.model = AutoModelForCausalLM.from_pretrained(
            model_path,
            trust_remote_code=True,
            device_map="auto",
            torch_dtype="auto",
        )

    def generate_json(self, prompt: str, max_new_tokens: int = 512) -> dict[str, Any]:
        messages = [
            {
                "role": "system",
                "content": (
                    "You are a bilingual data editor. Translate English customer-service data into natural "
                    "Simplified Chinese. Preserve meaning, keep factual grounding, do not invent new policy "
                    "details, and output valid JSON only. Use polite customer-service tone with 您 when "
                    "addressing the user. In education-finance context, translate 'discharge' as '减免' or "
                    "'免除', not as '退学'. Translate 'Federal Student Aid' as '联邦学生资助'. Keep acronyms like "
                    "TPD, FFEL, and TEACH when useful."
                ),
            },
            {"role": "user", "content": prompt},
        ]
        text = self.tokenizer.apply_chat_template(
            messages,
            tokenize=False,
            add_generation_prompt=True,
        )
        inputs = self.tokenizer(text, return_tensors="pt")
        device = self.model.device
        inputs = {key: value.to(device) for key, value in inputs.items()}

        with torch.no_grad():
            outputs = self.model.generate(
                **inputs,
                max_new_tokens=max_new_tokens,
                do_sample=False,
                temperature=None,
                top_p=None,
                pad_token_id=self.tokenizer.eos_token_id,
            )

        generated = outputs[0][inputs["input_ids"].shape[1] :]
        decoded = self.tokenizer.decode(generated, skip_special_tokens=True)
        return extract_json_object(clean_generation(decoded))


def build_knowledge_prompt(row: dict[str, Any]) -> str:
    payload = {
        "task": "Translate and lightly rewrite this knowledge fragment into concise Chinese customer-service knowledge-base style.",
        "requirements": [
            "Keep the policy meaning unchanged.",
            "Use natural Simplified Chinese.",
            "Keep the text factual and concise.",
            "Translate discharge in this context as 减免 or 免除, not 退学.",
            "Return JSON with keys: zh_doc_title, zh_title, zh_text_sp.",
        ],
        "input": {
            "doc_title": row.get("doc_title", ""),
            "title": row.get("title", ""),
            "text_sp": row.get("text_sp", ""),
        },
    }
    return json.dumps(payload, ensure_ascii=False)


def build_sft_prompt(row: dict[str, Any]) -> str:
    payload = {
        "task": "Translate this grounded dialogue sample into natural Chinese customer-service style.",
        "requirements": [
            "Preserve the factual meaning of each utterance.",
            "Keep the grounding spans aligned with the response.",
            "Translate all utterances and grounding text into Simplified Chinese.",
            "Do not invent policy details not present in the source.",
            "Use polite customer-service wording, preferring 您 over 你.",
            "Translate discharge in this context as 减免 or 免除, not 退学.",
            "Return JSON with keys: zh_user_query, zh_dialog_history, zh_grounding_spans, zh_response.",
            "zh_dialog_history must be a list of objects with keys role and utterance.",
            "zh_grounding_spans must be a list of objects with keys sp_id, zh_title, zh_text_sp.",
        ],
        "input": {
            "user_query": row.get("user_query", ""),
            "dialog_history": row.get("dialog_history", []),
            "grounding_spans": row.get("grounding_spans", []),
            "response": row.get("response", ""),
        },
    }
    return json.dumps(payload, ensure_ascii=False)


def translate_knowledge_rows(
    translator: LocalTranslator,
    source_path: Path,
    output_path: Path,
    limit: int | None,
) -> int:
    rows = load_jsonl(source_path)
    existing = load_existing_ids(output_path, "sp_id")
    processed = 0

    for row in rows:
        sp_id = str(row["sp_id"])
        if sp_id in existing:
            continue

        translated = translator.generate_json(build_knowledge_prompt(row))
        result = dict(row)
        result.update(
            {
                "language": "zh-CN",
                "translated_from": "en",
                "zh_doc_title": translated["zh_doc_title"],
                "zh_title": translated["zh_title"],
                "zh_text_sp": translated["zh_text_sp"],
            }
        )
        append_jsonl(output_path, result)
        existing.add(sp_id)
        processed += 1
        print(f"knowledge translated: {processed} | sp_id={sp_id}")

        if limit is not None and processed >= limit:
            break

    return processed


def translate_sft_rows(
    translator: LocalTranslator,
    source_path: Path,
    output_path: Path,
    limit: int | None,
) -> int:
    rows = load_jsonl(source_path)
    existing = load_existing_ids(output_path, "id")
    processed = 0

    for row in rows:
        row_id = str(row["id"])
        if row_id in existing:
            continue

        translated = translator.generate_json(build_sft_prompt(row), max_new_tokens=768)
        result = dict(row)
        result.update(
            {
                "language": "zh-CN",
                "translated_from": "en",
                "zh_user_query": translated["zh_user_query"],
                "zh_dialog_history": translated["zh_dialog_history"],
                "zh_grounding_spans": translated["zh_grounding_spans"],
                "zh_response": translated["zh_response"],
            }
        )
        append_jsonl(output_path, result)
        existing.add(row_id)
        processed += 1
        print(f"sft translated: {processed} | id={row_id}")

        if limit is not None and processed >= limit:
            break

    return processed


def main() -> None:
    parser = argparse.ArgumentParser(description="Translate Doc2Dial seed data into Chinese customer-service style.")
    parser.add_argument(
        "--model-path",
        default="models/Qwen3-4B-Instruct-2507",
        help="Local model path used for translation and rewrite.",
    )
    parser.add_argument(
        "--knowledge-in",
        default="data/processed/knowledge/knowledge_doc2dial_studentaid.jsonl",
        help="Source knowledge JSONL.",
    )
    parser.add_argument(
        "--knowledge-out",
        default="data/processed/knowledge/knowledge_doc2dial_studentaid_zh.jsonl",
        help="Output Chinese knowledge JSONL.",
    )
    parser.add_argument(
        "--sft-in",
        default="data/processed/sft/sft_grounded_doc2dial_studentaid.jsonl",
        help="Source grounded dialogue JSONL.",
    )
    parser.add_argument(
        "--sft-out",
        default="data/processed/sft/sft_grounded_doc2dial_studentaid_zh.jsonl",
        help="Output Chinese grounded dialogue JSONL.",
    )
    parser.add_argument(
        "--knowledge-limit",
        type=int,
        default=None,
        help="Translate at most this many new knowledge rows.",
    )
    parser.add_argument(
        "--sft-limit",
        type=int,
        default=None,
        help="Translate at most this many new grounded dialogue rows.",
    )
    args = parser.parse_args()

    translator = LocalTranslator(args.model_path)

    knowledge_count = translate_knowledge_rows(
        translator=translator,
        source_path=Path(args.knowledge_in),
        output_path=Path(args.knowledge_out),
        limit=args.knowledge_limit,
    )
    sft_count = translate_sft_rows(
        translator=translator,
        source_path=Path(args.sft_in),
        output_path=Path(args.sft_out),
        limit=args.sft_limit,
    )

    print(f"knowledge_new_rows={knowledge_count}")
    print(f"sft_new_rows={sft_count}")


if __name__ == "__main__":
    main()
