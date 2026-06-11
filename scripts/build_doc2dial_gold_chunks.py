from __future__ import annotations

import argparse
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from src.eval.doc2dial_gold_utils import (  # noqa: E402
    build_gold_chunks,
    parse_domains,
    repo_path,
    write_json,
    write_jsonl,
)


def main() -> None:
    parser = argparse.ArgumentParser(description="Build Doc2Dial span-aware gold chunk variants.")
    parser.add_argument("--doc-json", default="data/raw/doc2dial/doc2dial_doc.json")
    parser.add_argument("--domains", nargs="+", default=["all"])
    parser.add_argument(
        "--variant",
        required=True,
        choices=["span_atomic", "section_small", "section_medium"],
    )
    parser.add_argument("--output-root", default="data/knowledge/doc2dial_gold")
    parser.add_argument("--audit-path", default="reports/experiments/doc2dial_gold/chunk_build_audit.json")
    args = parser.parse_args()

    domains = parse_domains(args.domains)
    output_root = repo_path(args.output_root)
    chunks_by_domain, audit = build_gold_chunks(
        doc_json=repo_path(args.doc_json),
        domains=domains,
        variant=args.variant,
    )
    for domain, rows in chunks_by_domain.items():
        output_path = output_root / domain / f"chunks_{args.variant}_v1.jsonl"
        write_jsonl(output_path, rows)
        print(f"wrote {len(rows)} chunks -> {output_path}")
    write_json(repo_path(args.audit_path), audit)
    print(f"wrote audit -> {repo_path(args.audit_path)}")


if __name__ == "__main__":
    main()
