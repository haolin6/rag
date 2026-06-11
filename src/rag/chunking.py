from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable


@dataclass(frozen=True)
class SourceDocument:
    doc_id: str
    domain: str
    title: str
    source: str
    text: str


@dataclass(frozen=True)
class ChunkingConfig:
    max_chars: int = 1400
    overlap_chars: int = 160
    max_tokens: int = 600
    overlap_tokens: int = 80
    chunk_version: str = "v2"


def _slugify(value: str) -> str:
    cleaned = re.sub(r"[^0-9A-Za-z\u4e00-\u9fff]+", "-", value.strip().lower())
    return cleaned.strip("-") or "document"


def _split_markdown_sections(text: str) -> list[tuple[str, str]]:
    sections: list[tuple[str, list[str]]] = []
    current_title = "Document"
    current_lines: list[str] = []
    heading_pattern = re.compile(r"^(#{1,6})\s+(.+?)\s*$")

    for line in text.splitlines():
        match = heading_pattern.match(line)
        if match and current_lines:
            sections.append((current_title, current_lines))
            current_title = match.group(2).strip()
            current_lines = []
            continue
        if match:
            current_title = match.group(2).strip()
            continue
        current_lines.append(line)

    if current_lines:
        sections.append((current_title, current_lines))

    return [
        (title, "\n".join(lines).strip())
        for title, lines in sections
        if "\n".join(lines).strip()
    ]


def _paragraphs(text: str) -> list[str]:
    return [part.strip() for part in re.split(r"\n\s*\n", text) if part.strip()]


def estimate_token_count(text: str) -> int:
    """Lightweight token estimate without binding chunking to one tokenizer."""
    cjk_chars = re.findall(r"[\u4e00-\u9fff]", text)
    non_cjk_text = re.sub(r"[\u4e00-\u9fff]", " ", text)
    latin_or_number = re.findall(r"[A-Za-z0-9]+(?:[-'][A-Za-z0-9]+)?", non_cjk_text)
    punctuation = re.findall(r"[^\w\s]", non_cjk_text, flags=re.UNICODE)
    return len(cjk_chars) + len(latin_or_number) + max(0, len(punctuation) // 3)


def _split_long_text(text: str, config: ChunkingConfig) -> list[str]:
    if len(text) <= config.max_chars and estimate_token_count(text) <= config.max_tokens:
        return [text]

    pieces = re.findall(r"[\u4e00-\u9fff]|[A-Za-z0-9]+(?:[-'][A-Za-z0-9]+)?|[^\s]", text)
    chunks: list[str] = []
    current: list[str] = []
    current_chars = 0
    current_tokens = 0

    for piece in pieces:
        piece_len = len(piece)
        piece_tokens = estimate_token_count(piece)
        would_exceed = (
            current
            and (
                current_chars + piece_len > config.max_chars
                or current_tokens + piece_tokens > config.max_tokens
            )
        )
        if would_exceed:
            chunks.append(_join_token_pieces(current))
            overlap = _tail_by_token_budget(current, config.overlap_tokens, config.overlap_chars)
            current = overlap[:]
            current_chars = sum(len(item) for item in current)
            current_tokens = sum(estimate_token_count(item) for item in current)
        current.append(piece)
        current_chars += piece_len
        current_tokens += piece_tokens

    if current:
        chunks.append(_join_token_pieces(current))
    return [chunk for chunk in chunks if chunk]


def _join_token_pieces(pieces: Iterable[str]) -> str:
    text = " ".join(pieces)
    text = re.sub(r"\s+([\.,;:%\)\]\}])", r"\1", text)
    text = re.sub(r"([\(\[\{])\s+", r"\1", text)
    text = re.sub(r"([\u4e00-\u9fff])\s+([\u4e00-\u9fff])", r"\1\2", text)
    return text.strip()


def _tail_by_token_budget(
    pieces: list[str],
    max_tokens: int,
    max_chars: int,
) -> list[str]:
    tail: list[str] = []
    token_count = 0
    char_count = 0
    for piece in reversed(pieces):
        piece_tokens = estimate_token_count(piece)
        piece_chars = len(piece)
        if tail and (
            token_count + piece_tokens > max_tokens
            or char_count + piece_chars > max_chars
        ):
            break
        tail.append(piece)
        token_count += piece_tokens
        char_count += piece_chars
    return list(reversed(tail))


def _pack_paragraphs(paragraphs: list[str], config: ChunkingConfig) -> list[str]:
    chunks: list[str] = []
    current: list[str] = []
    current_chars = 0
    current_tokens = 0

    for paragraph in paragraphs:
        paragraph_chunks = _split_long_text(paragraph, config)
        for piece in paragraph_chunks:
            piece_chars = len(piece)
            piece_tokens = estimate_token_count(piece)
            would_exceed = (
                current
                and (
                    current_chars + piece_chars > config.max_chars
                    or current_tokens + piece_tokens > config.max_tokens
                )
            )
            if would_exceed:
                chunks.append("\n\n".join(current).strip())
                overlap = _tail_paragraphs(current, config.overlap_tokens, config.overlap_chars)
                current = overlap[:]
                current_chars = sum(len(item) for item in current)
                current_tokens = sum(estimate_token_count(item) for item in current)
            current.append(piece)
            current_chars += piece_chars
            current_tokens += piece_tokens

    if current:
        chunks.append("\n\n".join(current).strip())
    return [chunk for chunk in chunks if chunk]


def _tail_paragraphs(
    paragraphs: list[str],
    max_tokens: int,
    max_chars: int,
) -> list[str]:
    tail: list[str] = []
    token_count = 0
    char_count = 0
    for paragraph in reversed(paragraphs):
        paragraph_tokens = estimate_token_count(paragraph)
        paragraph_chars = len(paragraph)
        if tail and (
            token_count + paragraph_tokens > max_tokens
            or char_count + paragraph_chars > max_chars
        ):
            break
        if paragraph_tokens > max_tokens or paragraph_chars > max_chars:
            break
        tail.append(paragraph)
        token_count += paragraph_tokens
        char_count += paragraph_chars
    return list(reversed(tail))


def chunk_document(
    document: SourceDocument,
    config: ChunkingConfig | None = None,
) -> list[dict[str, object]]:
    cfg = config or ChunkingConfig()
    rows: list[dict[str, object]] = []
    chunk_index = 1
    doc_slug = _slugify(document.doc_id or document.title)

    for section_title, section_text in _split_markdown_sections(document.text):
        paragraphs = _paragraphs(section_text)
        for chunk_text in _pack_paragraphs(paragraphs, cfg):
            rows.append(
                {
                    "chunk_id": f"{document.domain}_{doc_slug}_{chunk_index:04d}",
                    "domain": document.domain,
                    "doc_id": document.doc_id,
                    "title": document.title,
                    "section": section_title,
                    "source": document.source,
                    "content": chunk_text,
                    "tags": [section_title, document.title],
                    "chunk_version": cfg.chunk_version,
                    "char_count": len(chunk_text),
                    "token_count_estimate": estimate_token_count(chunk_text),
                }
            )
            chunk_index += 1

    return rows


def load_text_document(path: Path, *, domain: str, source_prefix: str = "") -> SourceDocument:
    text = path.read_text(encoding="utf-8-sig")
    source = f"{source_prefix.rstrip('/')}/{path.name}" if source_prefix else str(path)
    return SourceDocument(
        doc_id=path.stem,
        domain=domain,
        title=path.stem.replace("_", " ").replace("-", " ").strip() or path.name,
        source=source,
        text=text,
    )
