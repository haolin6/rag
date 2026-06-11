import argparse
import json
from pathlib import Path
from typing import Any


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


def export_knowledge(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    exported: list[dict[str, Any]] = []
    for row in rows:
        exported.append(
            {
                "id": f"{row['domain']}::{row['doc_id']}::{row['sp_id']}",
                "source_dataset": row["source_dataset"],
                "domain": row["domain"],
                "doc_id": row["doc_id"],
                "doc_title": row.get("zh_doc_title", ""),
                "section_title": row.get("zh_title", ""),
                "knowledge_text": row.get("zh_text_sp", ""),
                "tag": row.get("tag", ""),
                "source_sp_id": row["sp_id"],
            }
        )
    return exported


def export_sft(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    exported: list[dict[str, Any]] = []
    for row in rows:
        grounding_texts = []
        for span in row.get("zh_grounding_spans", []):
            title = span.get("zh_title", "").strip()
            text = span.get("zh_text_sp", "").strip()
            merged = "\n".join(part for part in [title, text] if part).strip()
            if merged:
                grounding_texts.append(merged)

        exported.append(
            {
                "id": row["id"],
                "source_dataset": row["source_dataset"],
                "source_split": row.get("source_split", ""),
                "domain": row["domain"],
                "doc_id": row["doc_id"],
                "doc_title": row.get("doc_title", ""),
                "dialog_history": row.get("zh_dialog_history", []),
                "user_query": row.get("zh_user_query", ""),
                "grounding_texts": grounding_texts,
                "response": row.get("zh_response", ""),
                "source_turn_id": row.get("turn_id"),
                "source_dial_id": row.get("dial_id", ""),
            }
        )
    return exported


def main() -> None:
    parser = argparse.ArgumentParser(description="Export pure Chinese training files from bilingual Doc2Dial master data.")
    parser.add_argument(
        "--knowledge-in",
        default="data/processed/knowledge/knowledge_doc2dial_studentaid_zh.jsonl",
        help="Bilingual knowledge master file.",
    )
    parser.add_argument(
        "--knowledge-out",
        default="data/processed/knowledge/knowledge_doc2dial_studentaid_train_zh.jsonl",
        help="Chinese-only knowledge training file.",
    )
    parser.add_argument(
        "--sft-in",
        default="data/processed/sft/sft_grounded_doc2dial_studentaid_zh.jsonl",
        help="Bilingual grounded dialogue master file.",
    )
    parser.add_argument(
        "--sft-out",
        default="data/processed/sft/sft_grounded_doc2dial_studentaid_train_zh.jsonl",
        help="Chinese-only grounded dialogue training file.",
    )
    args = parser.parse_args()

    knowledge_rows = load_jsonl(Path(args.knowledge_in))
    sft_rows = load_jsonl(Path(args.sft_in))

    knowledge_export = export_knowledge(knowledge_rows)
    sft_export = export_sft(sft_rows)

    write_jsonl(Path(args.knowledge_out), knowledge_export)
    write_jsonl(Path(args.sft_out), sft_export)

    print(f"knowledge_rows={len(knowledge_export)}")
    print(f"sft_rows={len(sft_export)}")
    print(f"knowledge_out={args.knowledge_out}")
    print(f"sft_out={args.sft_out}")


if __name__ == "__main__":
    main()
