import json
from collections import Counter
from pathlib import Path


ROOT = Path(r"C:\Users\haolin6\Desktop\new project")
SOURCE_PATH = ROOT / "data" / "preference" / "preference_data_v2.jsonl"
OUTPUT_PATH = ROOT / "data" / "preference" / "preference_data_v2_dpo_openai.jsonl"
SUMMARY_PATH = ROOT / "reports" / "preference_dpo_v2_summary.md"

SYSTEM_PROMPT = (
    "你是一个中文客服助手。请优先基于提供的知识片段回答；"
    "信息不足时要明确说明，不要编造；需要澄清时请指出缺失条件；"
    "回复应礼貌、直接，并尽量给出下一步建议。"
)


def load_jsonl(path: Path) -> list[dict]:
    rows = []
    with path.open("r", encoding="utf-8") as handle:
        for line in handle:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows


def render_history(dialog_history: list) -> str:
    if not dialog_history:
        return ""

    lines: list[str] = []
    for item in dialog_history:
        if isinstance(item, str):
            lines.append(item.strip())
        elif isinstance(item, dict):
            role = item.get("role", "未知角色")
            content = item.get("content", "").strip()
            if content:
                lines.append(f"{role}：{content}")
        elif isinstance(item, (list, tuple)) and len(item) == 2:
            role, content = item
            if str(content).strip():
                lines.append(f"{role}：{str(content).strip()}")

    if not lines:
        return ""

    return "历史对话：\n" + "\n".join(lines)


def render_knowledge(snippets: list[str]) -> str:
    if not snippets:
        return ""

    lines = [f"{idx}. {snippet.strip()}" for idx, snippet in enumerate(snippets, start=1) if snippet.strip()]
    if not lines:
        return ""

    return "知识片段：\n" + "\n".join(lines)


def build_user_content(example: dict) -> str:
    sections: list[str] = []

    history_text = render_history(example.get("dialog_history", []))
    if history_text:
        sections.append(history_text)

    knowledge_text = render_knowledge(example.get("knowledge_snippets", []))
    if knowledge_text:
        sections.append(knowledge_text)

    user_query = example.get("user_query", "").strip()
    sections.append(f"当前问题：\n{user_query}")
    return "\n\n".join(sections)


def convert_example(example: dict) -> dict:
    user_content = build_user_content(example)
    return {
        "id": example["id"],
        "domain": example.get("domain", ""),
        "scenario_type": example.get("scenario_type", ""),
        "preference_dimensions": example.get("preference_dimensions", []),
        "source_type": example.get("source_type", ""),
        "reason": example.get("reason", ""),
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user_content},
        ],
        "chosen": {"role": "assistant", "content": example["chosen"].strip()},
        "rejected": {"role": "assistant", "content": example["rejected"].strip()},
    }


def write_jsonl(path: Path, rows: list[dict]) -> None:
    with path.open("w", encoding="utf-8") as handle:
        for row in rows:
            handle.write(json.dumps(row, ensure_ascii=False) + "\n")


def write_summary(path: Path, rows: list[dict]) -> None:
    domain_counter = Counter(row["domain"] for row in rows)
    scenario_counter = Counter(row["scenario_type"] for row in rows)
    dimension_counter = Counter()
    rows_with_history = 0
    rows_with_knowledge = 0
    max_user_chars = 0

    for row in rows:
        if "历史对话：" in row["messages"][1]["content"]:
            rows_with_history += 1
        if "知识片段：" in row["messages"][1]["content"]:
            rows_with_knowledge += 1
        max_user_chars = max(max_user_chars, len(row["messages"][1]["content"]))
        for dim in row.get("preference_dimensions", []):
            dimension_counter[dim] += 1

    lines = [
        "# Preference DPO v2 数据摘要",
        "",
        "## 概览",
        "",
        f"- 源文件：`{SOURCE_PATH}`",
        f"- 导出文件：`{OUTPUT_PATH}`",
        f"- 样本数：`{len(rows)}`",
        "- 格式：`openai` ranking pairwise",
        "- 训练方式：可直接接 `LlamaFactory` 的 `stage: dpo`",
        "",
        "## Prompt 构造",
        "",
        "- `messages[0]`：统一 system prompt，约束 groundedness、拒答、澄清和客服式表达。",
        "- `messages[1]`：把历史对话、知识片段和当前问题拼成一个 user turn，避免 history 结构不一致导致 pairwise 数据失配。",
        "- `chosen/rejected`：统一导出成 `assistant` message dict，直接映射到 pairwise 训练目标。",
        "",
        "## 统计",
        "",
        f"- 含历史对话样本：`{rows_with_history}`",
        f"- 含知识片段样本：`{rows_with_knowledge}`",
        f"- 最长 user prompt 字符数：`{max_user_chars}`",
        "",
        "## Domain 分布",
        "",
    ]

    for key, value in sorted(domain_counter.items()):
        lines.append(f"- `{key}`: `{value}`")

    lines.extend(["", "## Scenario 分布", ""])
    for key, value in sorted(scenario_counter.items()):
        lines.append(f"- `{key}`: `{value}`")

    lines.extend(["", "## Preference 维度分布", ""])
    for key, value in sorted(dimension_counter.items()):
        lines.append(f"- `{key}`: `{value}`")

    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> None:
    source_rows = load_jsonl(SOURCE_PATH)
    converted_rows = [convert_example(row) for row in source_rows]
    write_jsonl(OUTPUT_PATH, converted_rows)
    write_summary(SUMMARY_PATH, converted_rows)
    print(f"Exported {len(converted_rows)} rows to {OUTPUT_PATH}")
    print(f"Wrote summary to {SUMMARY_PATH}")


if __name__ == "__main__":
    main()
