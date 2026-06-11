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

from src.rag.chunking import ChunkingConfig, estimate_token_count


def _slugify(value: str) -> str:
    cleaned = re.sub(r"[^0-9A-Za-z\u4e00-\u9fff]+", "-", value.strip().lower())
    return cleaned.strip("-") or "document"


def _clean_text(value: object) -> str:
    text = str(value or "").strip()
    text = re.sub(r"\s+", " ", text)
    return text


def _sorted_spans(spans: object) -> list[dict[str, Any]]:
    if isinstance(spans, dict):
        rows = [row for row in spans.values() if isinstance(row, dict)]
    elif isinstance(spans, list):
        rows = [row for row in spans if isinstance(row, dict)]
    else:
        rows = []
    return sorted(
        rows,
        key=lambda item: (
            int(item.get("start_sp", 0) or 0),
            int(str(item.get("id_sp", "0")).split("_")[-1] or 0),
        ),
    )


def _is_heading(span: dict[str, Any]) -> bool:
    return str(span.get("tag", "")).lower().startswith("h")


def _tail_units(
    units: list[dict[str, str]],
    *,
    max_tokens: int,
    max_chars: int,
) -> list[dict[str, str]]:
    tail: list[dict[str, str]] = []
    token_count = 0
    char_count = 0
    for unit in reversed(units):
        text = unit["text"]
        unit_tokens = estimate_token_count(text)
        unit_chars = len(text)
        if tail and (token_count + unit_tokens > max_tokens or char_count + unit_chars > max_chars):
            break
        tail.append(unit)
        token_count += unit_tokens
        char_count += unit_chars
    return list(reversed(tail))


def _row_from_units(
    *,
    domain: str,
    doc_id: str,
    doc_title: str,
    section: str,
    source: str,
    units: list[dict[str, str]],
    chunk_index: int,
    chunk_version: str,
) -> dict[str, Any]:
    content = "\n\n".join(unit["text"] for unit in units).strip()
    span_ids = [unit["span_id"] for unit in units if unit.get("span_id")]
    return {
        "chunk_id": f"{domain}_{_slugify(doc_id)}_{chunk_index:04d}",
        "domain": domain,
        "doc_id": doc_id,
        "title": doc_title,
        "section": section,
        "source": source,
        "content": content,
        "tags": [section, doc_title],
        "chunk_type": "doc2dial_section_span_group",
        "span_ids": span_ids,
        "chunk_version": chunk_version,
        "char_count": len(content),
        "token_count_estimate": estimate_token_count(content),
    }


def chunk_doc2dial_document(
    doc: dict[str, Any],
    *,
    domain: str,
    config: ChunkingConfig,
    source_prefix: str,
) -> list[dict[str, Any]]:
    doc_id = str(doc.get("doc_id") or doc.get("title") or "document")
    doc_title = str(doc.get("title") or doc_id)
    source = f"{source_prefix.rstrip('/')}/{_slugify(doc_id)}" if source_prefix else f"IBM/doc2dial#{doc_id}"
    current_section = doc_title
    current_units: list[dict[str, str]] = []
    rows: list[dict[str, Any]] = []
    chunk_index = 1

    def flush() -> None:
        nonlocal chunk_index, current_units
        if not current_units:
            return
        rows.append(
            _row_from_units(
                domain=domain,
                doc_id=doc_id,
                doc_title=doc_title,
                section=current_section,
                source=source,
                units=current_units,
                chunk_index=chunk_index,
                chunk_version=config.chunk_version,
            )
        )
        chunk_index += 1
        current_units = _tail_units(
            current_units,
            max_tokens=config.overlap_tokens,
            max_chars=config.overlap_chars,
        )

    for span in _sorted_spans(doc.get("spans")):
        text = _clean_text(span.get("text_sp"))
        if not text:
            continue
        if _is_heading(span):
            flush()
            current_units = []
            current_section = _clean_text(span.get("title")) or text or doc_title
            continue

        unit = {
            "span_id": str(span.get("id_sp", "")),
            "text": text,
        }
        next_text = "\n\n".join([*(item["text"] for item in current_units), text]).strip()
        if current_units and (
            len(next_text) > config.max_chars
            or estimate_token_count(next_text) > config.max_tokens
        ):
            flush()
        current_units.append(unit)

    if current_units:
        rows.append(
            _row_from_units(
                domain=domain,
                doc_id=doc_id,
                doc_title=doc_title,
                section=current_section,
                source=source,
                units=current_units,
                chunk_index=chunk_index,
                chunk_version=config.chunk_version,
            )
        )

    return rows


def load_domain_docs(path: Path, domain: str) -> list[dict[str, Any]]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    doc_data = payload.get("doc_data", {})
    domain_docs = doc_data.get(domain)
    if not isinstance(domain_docs, dict):
        raise ValueError(f"No doc2dial documents found for domain={domain}")
    return [doc for doc in domain_docs.values() if isinstance(doc, dict)]


def write_jsonl(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as handle:
        for row in rows:
            handle.write(json.dumps(row, ensure_ascii=False) + "\n")


def main() -> None:
    parser = argparse.ArgumentParser(description="Build semantic chunks from Doc2Dial document spans.")
    parser.add_argument("--doc-json", default="data/raw/doc2dial/doc2dial_doc.json")
    parser.add_argument("--domain", required=True)
    parser.add_argument("--output-path", required=True)
    parser.add_argument("--source-prefix", default="")
    parser.add_argument("--max-chars", type=int, default=1400)
    parser.add_argument("--overlap-chars", type=int, default=160)
    parser.add_argument("--max-tokens", type=int, default=600)
    parser.add_argument("--overlap-tokens", type=int, default=80)
    parser.add_argument("--chunk-version", default="doc2dial_semantic_v2")
    args = parser.parse_args()

    config = ChunkingConfig(
        max_chars=args.max_chars,
        overlap_chars=args.overlap_chars,
        max_tokens=args.max_tokens,
        overlap_tokens=args.overlap_tokens,
        chunk_version=args.chunk_version,
    )
    rows: list[dict[str, Any]] = []
    for doc in load_domain_docs(Path(args.doc_json), args.domain):
        rows.extend(
            chunk_doc2dial_document(
                doc,
                domain=args.domain,
                config=config,
                source_prefix=args.source_prefix,
            )
        )

    if not rows:
        raise ValueError(f"No chunks generated for domain={args.domain}")
    write_jsonl(Path(args.output_path), rows)
    max_tokens = max(int(row["token_count_estimate"]) for row in rows)
    print(
        f"wrote {len(rows)} chunks to {args.output_path} "
        f"(domain={args.domain}, max_token_estimate={max_tokens})"
    )


if __name__ == "__main__":
    main()
