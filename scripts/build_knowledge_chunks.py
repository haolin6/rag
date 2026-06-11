from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from src.rag.chunking import ChunkingConfig, chunk_document, load_text_document


def iter_input_files(input_dir: Path) -> list[Path]:
    paths: list[Path] = []
    for pattern in ("*.md", "*.txt"):
        paths.extend(input_dir.rglob(pattern))
    return sorted(path for path in paths if path.is_file())


def main() -> None:
    parser = argparse.ArgumentParser(description="Build section-aware knowledge chunks JSONL.")
    parser.add_argument("--input-dir", required=True, help="Directory with source .md/.txt files.")
    parser.add_argument("--domain", required=True, help="Domain id, for example studentaid.")
    parser.add_argument("--output-path", required=True, help="Output chunks JSONL path.")
    parser.add_argument("--source-prefix", default="", help="Optional source URL/path prefix.")
    parser.add_argument("--max-chars", type=int, default=1400)
    parser.add_argument("--overlap-chars", type=int, default=160)
    parser.add_argument("--max-tokens", type=int, default=600)
    parser.add_argument("--overlap-tokens", type=int, default=80)
    parser.add_argument("--chunk-version", default="v2")
    args = parser.parse_args()

    input_dir = Path(args.input_dir)
    output_path = Path(args.output_path)
    config = ChunkingConfig(
        max_chars=args.max_chars,
        overlap_chars=args.overlap_chars,
        max_tokens=args.max_tokens,
        overlap_tokens=args.overlap_tokens,
        chunk_version=args.chunk_version,
    )

    rows: list[dict[str, object]] = []
    for path in iter_input_files(input_dir):
        document = load_text_document(path, domain=args.domain, source_prefix=args.source_prefix)
        rows.extend(chunk_document(document, config))

    if not rows:
        raise ValueError(f"No .md or .txt files found under {input_dir}")

    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", encoding="utf-8") as handle:
        for row in rows:
            handle.write(json.dumps(row, ensure_ascii=False) + "\n")

    print(f"wrote {len(rows)} chunks to {output_path}")


if __name__ == "__main__":
    main()
