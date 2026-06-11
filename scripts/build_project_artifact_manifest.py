"""Build a lightweight hash manifest for core project artifacts."""

from __future__ import annotations

import argparse
import hashlib
import json
from datetime import date
from pathlib import Path
from typing import Any


DEFAULT_PATTERNS = [
    "requirements*.txt",
    "environment-*.yml",
    "configs/**/*.yaml",
    "data/eval/*.jsonl",
    "data/knowledge/**/*.jsonl",
    "src/**/*.py",
    "scripts/*.py",
    "reports/*_v1.csv",
    "reports/*_v1.json",
    "reports/manual_quality_review_full48_*.json",
    "reports/environment_manifest_consistency_*.json",
    "reports/langchain_local_model_gate_*.json",
    "reports/goal_completion_audit_*.json",
    "reports/goal_gap_classification_*.json",
    "reports/document_claim_staleness_*.json",
    "reports/project_verification_runner_*.json",
    "reports/project_claim_gates_*.json",
    "reports/environment_reproducibility_claim_policy_*.json",
    "reports/llamafactory_gpu_smoke_*.json",
    "reports/llamafactory_gpu_smoke_evidence_check_*.json",
    "reports/llamafactory_env_manifest_alignment_*.json",
    "reports/llamafactory_historical_gpu_env_manifest_alignment_*.json",
    "reports/llamafactory_cuda_alignment_plan_*.json",
    "reports/llamafactory_cuda_alignment_attempt_*.json",
    "reports/llamafactory_env_boundary_regression_*.json",
]
EXCLUDED_PARTS = {
    ".venv_cleanroom_runtime",
    ".venv_full_ml_cleanroom",
    ".tmp",
    ".cache",
    "repos",
    "saves",
    "models",
}


def _should_skip(path: Path) -> bool:
    return any(part in EXCLUDED_PARTS for part in path.parts)


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def build_manifest(root: Path, patterns: list[str]) -> dict[str, Any]:
    files: dict[str, dict[str, Any]] = {}
    for pattern in patterns:
        for path in root.glob(pattern):
            if not path.is_file() or _should_skip(path.relative_to(root)):
                continue
            relative = path.relative_to(root).as_posix()
            files[relative] = {
                "bytes": path.stat().st_size,
                "sha256": _sha256(path),
            }
    return {
        "generated_date": date.today().isoformat(),
        "root": str(root),
        "patterns": patterns,
        "file_count": len(files),
        "files": dict(sorted(files.items())),
    }


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", default=".")
    parser.add_argument("--json-out", required=True)
    parser.add_argument("--patterns", nargs="*", default=DEFAULT_PATTERNS)
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    root = Path(args.root).resolve()
    payload = build_manifest(root=root, patterns=args.patterns)
    output = Path(args.json_out)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"file_count: {payload['file_count']}")
    print(f"wrote json manifest to {output}")


if __name__ == "__main__":
    main()
