import argparse
import json
from pathlib import Path
from typing import Any


DEFAULT_SYSTEM_PROMPT = (
    "你是一个中文客服助手。请严格基于提供的知识片段和对话上下文回答用户问题，"
    "不要编造政策细节；如果知识不足，就明确说明信息不足。"
)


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


def render_history(dialog_history: list[dict[str, str]]) -> str:
    if not dialog_history:
        return "无"

    rendered = []
    for turn in dialog_history:
        role = turn.get("role", "")
        speaker = "用户" if role == "user" else "助手"
        utterance = turn.get("utterance", "").strip()
        rendered.append(f"{speaker}：{utterance}")
    return "\n".join(rendered)


def render_grounding(grounding_texts: list[str]) -> str:
    if not grounding_texts:
        return "无"
    parts = []
    for index, text in enumerate(grounding_texts, start=1):
        parts.append(f"[知识片段{index}]\n{text.strip()}")
    return "\n\n".join(parts)


def build_user_content(row: dict[str, Any]) -> str:
    grounding_block = render_grounding(row.get("grounding_texts", []))
    history_block = render_history(row.get("dialog_history", []))
    user_query = row.get("user_query", "").strip()

    return (
        "请阅读以下知识片段和历史对话，并回答当前用户问题。\n\n"
        f"知识片段：\n{grounding_block}\n\n"
        f"历史对话：\n{history_block}\n\n"
        f"当前用户问题：\n{user_query}"
    )


def convert_rows(rows: list[dict[str, Any]], system_prompt: str) -> list[dict[str, Any]]:
    converted: list[dict[str, Any]] = []
    for row in rows:
        converted.append(
            {
                "id": row["id"],
                "source_dataset": row.get("source_dataset", ""),
                "source_split": row.get("source_split", ""),
                "domain": row.get("domain", ""),
                "doc_id": row.get("doc_id", ""),
                "messages": [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": build_user_content(row)},
                    {"role": "assistant", "content": row.get("response", "").strip()},
                ],
            }
        )
    return converted


def main() -> None:
    parser = argparse.ArgumentParser(description="Export Chinese Doc2Dial data to chat-style SFT messages format.")
    parser.add_argument(
        "--input",
        default="data/processed/sft/sft_grounded_doc2dial_studentaid_train_zh.jsonl",
        help="Chinese-only grounded dialogue training file.",
    )
    parser.add_argument(
        "--output",
        default="data/processed/sft/sft_grounded_doc2dial_studentaid_messages.jsonl",
        help="Chat-style SFT messages output file.",
    )
    parser.add_argument(
        "--system-prompt",
        default=DEFAULT_SYSTEM_PROMPT,
        help="System prompt used in each training sample.",
    )
    args = parser.parse_args()

    rows = load_jsonl(Path(args.input))
    converted = convert_rows(rows, args.system_prompt)
    write_jsonl(Path(args.output), converted)

    print(f"rows={len(converted)}")
    print(f"output={args.output}")


if __name__ == "__main__":
    main()
