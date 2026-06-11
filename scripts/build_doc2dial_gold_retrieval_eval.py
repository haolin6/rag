from __future__ import annotations

import argparse
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from src.eval.doc2dial_gold_utils import (  # noqa: E402
    extract_gold_eval_cases,
    parse_domains,
    repo_path,
    write_json,
    write_jsonl,
)


def _default_context_path(output_path: Path) -> Path:
    name = output_path.name
    if "validation_v1" in name:
        return output_path.with_name(name.replace("validation_v1", "validation_context_v1"))
    return output_path.with_name(f"{output_path.stem}_context{output_path.suffix}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Build Doc2Dial gold-span retrieval eval JSONL.")
    parser.add_argument("--doc-json", default="data/raw/doc2dial/doc2dial_doc.json")
    parser.add_argument("--dial-json", default="data/raw/doc2dial/doc2dial_dial_validation.json")
    parser.add_argument("--domains", nargs="+", default=["all"])
    parser.add_argument("--split", default="validation")
    parser.add_argument("--da-filter", default="query_solution")
    parser.add_argument("--output-path", default="data/eval/doc2dial_gold_retrieval_validation_v1.jsonl")
    parser.add_argument("--context-output-path", default="")
    parser.add_argument("--audit-path", default="reports/experiments/doc2dial_gold/eval_build_audit.json")
    args = parser.parse_args()

    output_path = repo_path(args.output_path)
    context_output_path = repo_path(args.context_output_path) if args.context_output_path else _default_context_path(output_path)
    domains = parse_domains(args.domains)

    main_cases, context_cases, audit = extract_gold_eval_cases(
        doc_json=repo_path(args.doc_json),
        dial_json=repo_path(args.dial_json),
        domains=domains,
        split=args.split,
        da_filter=args.da_filter,
    )
    write_jsonl(output_path, main_cases)
    write_jsonl(context_output_path, context_cases)
    write_json(repo_path(args.audit_path), audit)

    print(f"wrote main eval cases: {len(main_cases)} -> {output_path}")
    print(f"wrote context eval cases: {len(context_cases)} -> {context_output_path}")
    print(f"wrote audit -> {repo_path(args.audit_path)}")


if __name__ == "__main__":
    main()
