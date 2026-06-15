from __future__ import annotations

import argparse
import json

from src.eval.aligned_router_eval_dataset import (
    load_jsonl,
    repo_path,
    validate_router_cases,
    write_json,
)


def main() -> None:
    parser = argparse.ArgumentParser(description="Inspect and validate eval_case_v1 datasets.")
    parser.add_argument("path")
    parser.add_argument("--profile", choices=["smoke", "formal", "none"], default="none")
    parser.add_argument("--stats-out", default="")
    args = parser.parse_args()

    rows = load_jsonl(repo_path(args.path))
    profile = None if args.profile == "none" else str(args.profile)
    errors, stats = validate_router_cases(rows, profile=profile)
    payload = {
        "path": args.path,
        "profile": profile or "none",
        "passed": not errors,
        "errors": errors,
        "stats": stats,
    }
    if args.stats_out:
        write_json(repo_path(args.stats_out), payload)
    print(json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True))
    if errors:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
