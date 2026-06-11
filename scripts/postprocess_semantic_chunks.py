from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from src.rag.chunking import estimate_token_count


NAVIGATION_EXACT = {
    "learn more",
    "log in to start",
    "get aid estimate",
    "go to the fafsa form",
    "explore other aid options",
    "disability home",
}

NAVIGATION_PREFIXES = (
    "go to ",
    "explore ",
    "return to ",
    "use our ",
)

QUESTION_SECTION_MARKERS = (
    "faq",
    "faqs",
    "trending topics",
    "how do i",
    "how do i...?",
)

QUESTION_LEAD_PATTERNS = (
    r"^help\b.*",
    r"^curious about\b.*",
    r"^you could type\b.*",
    r"^simply type\b.*",
    r"^type\s*:.*",
)


def _normalize_spaces(text: str) -> str:
    return re.sub(r"\s+", " ", text.strip())


def _sentences(text: str) -> list[str]:
    parts = re.split(r"(?<=[\?\.!])\s+|\n+", text.strip())
    return [part.strip() for part in parts if part.strip()]


def _is_question_sentence(sentence: str) -> bool:
    return bool(re.search(r"\?\s*[\"']?$", sentence.strip()))


def _is_short_prompt_fragment(sentence: str) -> bool:
    if estimate_token_count(sentence) <= 8:
        return True
    lowered = sentence.lower()
    return any(re.match(pattern, lowered) for pattern in QUESTION_LEAD_PATTERNS)


def _is_navigation_only(content: str) -> bool:
    normalized = _normalize_spaces(content).lower()
    if normalized in NAVIGATION_EXACT:
        return True
    if estimate_token_count(content) <= 8 and normalized.startswith(NAVIGATION_PREFIXES):
        return True
    return False


def _strip_question_leads(sentences: list[str]) -> list[str]:
    stripped: list[str] = []
    for sentence in sentences:
        lowered = sentence.lower()
        if any(re.match(pattern, lowered) for pattern in QUESTION_LEAD_PATTERNS):
            continue
        stripped.append(sentence)
    return stripped


def _is_question_only(row: dict[str, Any]) -> bool:
    content = str(row.get("content", "") or "").strip()
    if "?" not in content:
        return False
    token_count = int(row.get("token_count_estimate") or estimate_token_count(content))
    if token_count > 100:
        return False

    section = str(row.get("section", "") or "").lower()
    section_suggests_index = any(marker in section for marker in QUESTION_SECTION_MARKERS)
    sentences = _strip_question_leads(_sentences(content))
    if not sentences:
        return False

    question_count = sum(1 for sentence in sentences if _is_question_sentence(sentence))
    non_questions = [
        sentence for sentence in sentences if not _is_question_sentence(sentence)
    ]
    if question_count == len(sentences):
        return True
    if question_count >= 3 and len(non_questions) <= 1:
        return True
    if question_count >= 1 and all(_is_short_prompt_fragment(sentence) for sentence in non_questions):
        return True
    if section_suggests_index and question_count >= max(1, len(sentences) - 1):
        return True
    return False


def classify_chunk(row: dict[str, Any]) -> tuple[str, str]:
    content = str(row.get("content", "") or "")
    token_count = int(row.get("token_count_estimate") or estimate_token_count(content))

    if _is_navigation_only(content):
        return "drop", "navigation_only"
    if _is_question_only(row):
        return "drop", "question_only"
    if token_count < 30:
        return "keep", "short_kept"
    return "keep", "answerable"


def load_jsonl(path: Path) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    with path.open("r", encoding="utf-8") as handle:
        for line in handle:
            cleaned = line.strip()
            if cleaned:
                rows.append(json.loads(cleaned))
    return rows


def write_jsonl(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as handle:
        for row in rows:
            handle.write(json.dumps(row, ensure_ascii=False) + "\n")


def write_question_audit_markdown(path: Path, audit_rows: list[dict[str, Any]]) -> None:
    question_rows = [row for row in audit_rows if row["reason"] == "question_only"]
    path.parent.mkdir(parents=True, exist_ok=True)
    lines = [
        "# Pure Question Chunk Audit",
        "",
        f"question_only_count: {len(question_rows)}",
        "",
    ]
    for row in question_rows:
        lines.extend(
            [
                f"## {row['chunk_id']}",
                "",
                f"- domain: `{row.get('domain', '')}`",
                f"- title: {row.get('title', '')}",
                f"- section: {row.get('section', '')}",
                f"- span_ids: `{', '.join(str(item) for item in row.get('span_ids', []))}`",
                f"- decision: `{row['decision']}`",
                f"- reason: `{row['reason']}`",
                "",
                "```text",
                str(row.get("content", "")),
                "```",
                "",
            ]
        )
    path.write_text("\n".join(lines), encoding="utf-8")


def postprocess_rows(rows: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    clean_rows: list[dict[str, Any]] = []
    audit_rows: list[dict[str, Any]] = []
    for row in rows:
        decision, reason = classify_chunk(row)
        next_row = {
            **row,
            "chunk_quality": reason,
            "retrieval_enabled": decision == "keep",
        }
        if decision == "keep":
            clean_rows.append(next_row)
        else:
            audit_rows.append(
                {
                    "decision": decision,
                    "reason": reason,
                    "chunk_id": row.get("chunk_id", ""),
                    "domain": row.get("domain", ""),
                    "title": row.get("title", ""),
                    "section": row.get("section", ""),
                    "span_ids": row.get("span_ids", []),
                    "token_count_estimate": row.get("token_count_estimate", ""),
                    "char_count": row.get("char_count", ""),
                    "content": row.get("content", ""),
                }
            )
    return clean_rows, audit_rows


def main() -> None:
    parser = argparse.ArgumentParser(description="Filter noisy semantic chunks and audit removals.")
    parser.add_argument("--input-path", required=True)
    parser.add_argument("--output-path", required=True)
    parser.add_argument("--audit-jsonl", required=True)
    parser.add_argument("--question-audit-md", required=True)
    args = parser.parse_args()

    rows = load_jsonl(Path(args.input_path))
    clean_rows, audit_rows = postprocess_rows(rows)
    write_jsonl(Path(args.output_path), clean_rows)
    write_jsonl(Path(args.audit_jsonl), audit_rows)
    write_question_audit_markdown(Path(args.question_audit_md), audit_rows)

    reason_counts: dict[str, int] = {}
    for row in audit_rows:
        reason = str(row["reason"])
        reason_counts[reason] = reason_counts.get(reason, 0) + 1

    print(f"input_rows: {len(rows)}")
    print(f"clean_rows: {len(clean_rows)}")
    print(f"dropped_rows: {len(audit_rows)}")
    for reason, count in sorted(reason_counts.items()):
        print(f"{reason}: {count}")


if __name__ == "__main__":
    main()
