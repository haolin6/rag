from __future__ import annotations

import argparse
import csv
import json
import shutil
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import yaml

from src.eval.aligned_runtime_retrieval_runner import run_aligned_runtime_retrieval
from src.eval.doc2dial_gold_utils import load_jsonl
from src.runtime.config_loader import REPO_ROOT


DEFAULT_CASES = REPO_ROOT / "data" / "eval" / "doc2dial_gold_retrieval_validation_v1.jsonl"
DEFAULT_SELECTED_ROUTER_CONFIG = (
    REPO_ROOT
    / "reports"
    / "experiments"
    / "optimization"
    / "router_tuning_v1"
    / "candidate_configs"
    / "alias_expansion"
    / "runtime.yaml"
)
DEFAULT_OUTPUT_DIR = REPO_ROOT / "reports" / "experiments" / "optimization" / "retrieval_failure_analysis_v1"
DEFAULT_HARD_CANDIDATES = REPO_ROOT / "data" / "eval" / "retrieval_hard_regression_candidate_v1.jsonl"
RETRIEVAL_VARIANTS = ("tfidf", "bm25_only", "dense_only", "hybrid_rrf")
WIN_LOSS_PAIRS = (
    ("tfidf", "bm25_only"),
    ("tfidf", "dense_only"),
    ("tfidf", "hybrid_rrf"),
)
HISTORY_MARKERS = {
    "it",
    "this",
    "that",
    "they",
    "them",
    "there",
    "those",
    "these",
    "one",
    "else",
    "same",
    "still",
    "then",
    "again",
    "what about",
    "how about",
    "do that",
    "should i",
}


def _utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def _relative(path: Path) -> str:
    try:
        return str(path.resolve().relative_to(REPO_ROOT.resolve())).replace("\\", "/")
    except ValueError:
        return str(path)


def repo_path(path: str | Path) -> Path:
    candidate = Path(path)
    return candidate if candidate.is_absolute() else REPO_ROOT / candidate


def _read_jsonl(path: Path) -> list[dict[str, Any]]:
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def _write_jsonl(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as handle:
        for row in rows:
            handle.write(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n")


def _write_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if not rows:
        path.write_text("", encoding="utf-8")
        return
    keys = sorted({key for row in rows for key in row})
    preferred = [
        "bucket",
        "case_count",
        "share_of_tfidf_route_correct_misses",
        "variant_a",
        "variant_b",
        "both_hit",
        "a_only_hit",
        "b_only_hit",
        "both_miss",
        "route_correct_case_count",
    ]
    fieldnames = [key for key in preferred if key in keys]
    fieldnames.extend(key for key in keys if key not in set(fieldnames))
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def _write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True), encoding="utf-8")


def _load_yaml(path: Path) -> dict[str, Any]:
    return yaml.safe_load(path.read_text(encoding="utf-8")) or {}


def _dump_yaml(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(yaml.safe_dump(payload, allow_unicode=True, sort_keys=False), encoding="utf-8")


def _path_for_config(path: Path) -> str:
    try:
        return str(path.resolve().relative_to(REPO_ROOT.resolve())).replace("\\", "/")
    except ValueError:
        return str(path.resolve())


def _as_int(value: Any) -> int | None:
    if value in {"", None}:
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def _case_id(row: dict[str, Any]) -> str:
    return str(row.get("case_id") or row.get("id") or "")


def _index(rows: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    return {_case_id(row): row for row in rows}


def _variant_dir(output_dir: Path, variant: str) -> Path:
    return output_dir / "runtime_variants" / variant


def _prepare_topk_runtime_config(
    *,
    selected_runtime_config_path: Path,
    output_dir: Path,
    retrieval_top_k: int,
) -> Path:
    base_payload = _load_yaml(selected_runtime_config_path)
    source_domain_dir = repo_path(str(base_payload.get("domain_config_dir", "configs/domains_doc2dial_runtime")))
    target_dir = output_dir / "candidate_configs" / f"retrieval_top_{retrieval_top_k}" / "domains"
    target_dir.mkdir(parents=True, exist_ok=True)
    for source_path in sorted(source_domain_dir.glob("*.yaml")):
        target_path = target_dir / source_path.name
        shutil.copy2(source_path, target_path)
        payload = _load_yaml(target_path)
        payload["retrieval_top_k"] = retrieval_top_k
        payload["bm25_candidate_k"] = retrieval_top_k
        payload["dense_candidate_k"] = retrieval_top_k
        _dump_yaml(target_path, payload)

    runtime_payload = dict(base_payload)
    runtime_payload["domain_config_dir"] = _path_for_config(target_dir)
    runtime_path = output_dir / "candidate_configs" / f"retrieval_top_{retrieval_top_k}" / "runtime.yaml"
    _dump_yaml(runtime_path, runtime_payload)
    return runtime_path


def ensure_runtime_variant_outputs(
    *,
    cases_path: Path,
    selected_runtime_config_path: Path,
    output_dir: Path,
    run_id: str,
    top_k: int,
    depth_top_k: int,
    limit: int | None = None,
) -> dict[str, Path]:
    variant_dirs: dict[str, Path] = {}
    for variant in RETRIEVAL_VARIANTS:
        run_aligned_runtime_retrieval(
            cases_path=cases_path,
            runtime_config_path=selected_runtime_config_path,
            output_dir=_variant_dir(output_dir, variant),
            run_id=f"{run_id}_{variant}_top{top_k}",
            top_k=top_k,
            limit=limit,
            retrieval_variant=variant,
            result_type="diagnostic",
        )
        variant_dirs[variant] = _variant_dir(output_dir, variant)

    depth_runtime_config = _prepare_topk_runtime_config(
        selected_runtime_config_path=selected_runtime_config_path,
        output_dir=output_dir,
        retrieval_top_k=depth_top_k,
    )
    depth_dir = output_dir / "runtime_variants_top100" / "tfidf"
    run_aligned_runtime_retrieval(
        cases_path=cases_path,
        runtime_config_path=depth_runtime_config,
        output_dir=depth_dir,
        run_id=f"{run_id}_tfidf_top{depth_top_k}",
        top_k=depth_top_k,
        limit=limit,
        retrieval_variant="tfidf",
        result_type="diagnostic",
    )
    variant_dirs["tfidf_top100"] = depth_dir
    return variant_dirs


def _load_variant_tables(variant_dirs: dict[str, Path]) -> dict[str, dict[str, dict[str, Any]]]:
    tables: dict[str, dict[str, dict[str, Any]]] = {}
    for variant, directory in variant_dirs.items():
        tables[variant] = {
            "details": _index(_read_jsonl(directory / "details.jsonl")),
            "failure": _index(_read_jsonl(directory / "failure_attribution.jsonl")),
            "predictions": _index(_read_jsonl(directory / "predictions.jsonl")),
        }
    return tables


def _is_hit(row: dict[str, Any] | None) -> bool:
    return bool((row or {}).get("routed_hit_at_20", False))


def _is_route_correct(row: dict[str, Any] | None) -> bool:
    return bool((row or {}).get("route_correct", False))


def _history_required_heuristic(case: dict[str, Any], detail: dict[str, Any]) -> bool:
    if not case.get("dialog_history"):
        return False
    query = str(detail.get("original_query") or case.get("query") or "").strip().lower()
    if not query:
        return False
    token_count = len(query.replace("?", " ").replace(".", " ").split())
    return token_count <= 9 or any(marker in query for marker in HISTORY_MARKERS)


def _metadata_missing_heuristic(detail: dict[str, Any], failure: dict[str, Any]) -> bool:
    oracle_doc_rank = _as_int(detail.get("oracle_doc_rank"))
    oracle_span_rank = _as_int(failure.get("oracle_span_rank"))
    return oracle_doc_rank is not None and oracle_doc_rank <= 20 and oracle_span_rank is None


def _top_hit_summary(prediction: dict[str, Any], limit: int = 5) -> list[dict[str, Any]]:
    hits = ((prediction.get("retrieval") or {}).get("top_hits") or [])[:limit]
    output: list[dict[str, Any]] = []
    for index, hit in enumerate(hits, start=1):
        output.append(
            {
                "rank": index,
                "doc_id": hit.get("doc_id", ""),
                "span_ids": hit.get("span_ids", []),
                "title": hit.get("title", ""),
                "section": hit.get("section", ""),
                "score": hit.get("score", ""),
                "retrieval_backend": hit.get("retrieval_backend", ""),
            }
        )
    return output


def _assign_buckets(
    *,
    case: dict[str, Any],
    tfidf_detail: dict[str, Any],
    tfidf_failure: dict[str, Any],
    variant_failures: dict[str, dict[str, Any]],
    top100_failure: dict[str, Any] | None,
) -> list[str]:
    buckets: list[str] = []
    tfidf_hit = _is_hit(variant_failures.get("tfidf"))
    bm25_hit = _is_hit(variant_failures.get("bm25_only"))
    dense_hit = _is_hit(variant_failures.get("dense_only"))
    hybrid_hit = _is_hit(variant_failures.get("hybrid_rrf"))

    if not tfidf_hit and bm25_hit:
        buckets.append("bm25_only_hit")
    if not tfidf_hit and not bm25_hit:
        buckets.append("all_sparse_miss")
    if not tfidf_hit and (dense_hit or hybrid_hit):
        buckets.append("dense_rescue")
    if _history_required_heuristic(case, tfidf_detail):
        buckets.append("history_required_miss")
    if _metadata_missing_heuristic(tfidf_detail, tfidf_failure):
        buckets.append("metadata_missing_miss")

    top100_rank = _as_int((top100_failure or {}).get("routed_span_rank"))
    if top100_rank is not None and 20 < top100_rank <= 100:
        buckets.append("candidate_depth_miss")

    if not buckets:
        buckets.append("true_hard_miss")
    if not (bm25_hit or dense_hit or hybrid_hit) and "candidate_depth_miss" not in buckets:
        if "true_hard_miss" not in buckets:
            buckets.append("true_hard_miss")
    return sorted(set(buckets))


def build_failure_analysis(
    *,
    cases_path: Path,
    variant_dirs: dict[str, Path],
    output_dir: Path,
    run_id: str,
    hard_candidates_path: Path,
) -> dict[str, Any]:
    cases = load_jsonl(cases_path)
    cases_by_id = {_case_id(row): row for row in cases}
    tables = _load_variant_tables(variant_dirs)
    tfidf_failures = tables["tfidf"]["failure"]
    tfidf_details = tables["tfidf"]["details"]
    tfidf_predictions = tables["tfidf"]["predictions"]
    top100_failures = tables.get("tfidf_top100", {}).get("failure", {})

    route_correct_ids = [
        case_id for case_id, row in tfidf_failures.items() if bool(row.get("route_correct", False))
    ]
    tfidf_route_correct_miss_ids = [
        case_id for case_id in route_correct_ids if not bool(tfidf_failures[case_id].get("routed_hit_at_20", False))
    ]

    examples: list[dict[str, Any]] = []
    bucket_counter: Counter[str] = Counter()
    hard_candidate_rows: list[dict[str, Any]] = []
    for case_id in tfidf_route_correct_miss_ids:
        case = cases_by_id[case_id]
        detail = tfidf_details.get(case_id, {})
        failure = tfidf_failures[case_id]
        variant_failure = {
            variant: tables[variant]["failure"].get(case_id, {}) for variant in RETRIEVAL_VARIANTS
        }
        buckets = _assign_buckets(
            case=case,
            tfidf_detail=detail,
            tfidf_failure=failure,
            variant_failures=variant_failure,
            top100_failure=top100_failures.get(case_id),
        )
        bucket_counter.update(buckets)
        top100_rank = _as_int((top100_failures.get(case_id) or {}).get("routed_span_rank"))
        example = {
            "case_id": case_id,
            "gold_domain": case.get("domain", ""),
            "gold_doc_id": case.get("doc_id", ""),
            "gold_span_ids": case.get("gold_spans", []),
            "query": case.get("query", ""),
            "has_dialog_history": bool(case.get("dialog_history")),
            "failure_buckets": buckets,
            "tfidf_oracle_span_rank": failure.get("oracle_span_rank", ""),
            "tfidf_routed_span_rank": failure.get("routed_span_rank", ""),
            "tfidf_top100_routed_span_rank": top100_rank or "",
            "variant_hits": {
                variant: _is_hit(variant_failure.get(variant)) for variant in RETRIEVAL_VARIANTS
            },
            "top_hits": _top_hit_summary(tfidf_predictions.get(case_id, {})),
        }
        examples.append(example)
        if "true_hard_miss" in buckets or "candidate_depth_miss" in buckets or "dense_rescue" in buckets:
            candidate = dict(case)
            candidate["failure_bucket"] = buckets
            candidate["source_run_id"] = run_id
            candidate["allowed_use"] = ["diagnostic_regression"]
            candidate["forbidden_use"] = ["training", "hidden"]
            candidate["notes"] = (
                "Transparent hard retrieval regression candidate from O04; "
                "gold doc_id/span_ids are unchanged and this is not training or hidden data."
            )
            hard_candidate_rows.append(candidate)

    slice_rows = [
        {
            "bucket": bucket,
            "case_count": count,
            "share_of_tfidf_route_correct_misses": round(count / (len(tfidf_route_correct_miss_ids) or 1), 6),
        }
        for bucket, count in sorted(bucket_counter.items(), key=lambda item: (-item[1], item[0]))
    ]

    win_loss_rows = _build_win_loss_rows(tables, route_correct_ids)
    report_md = _build_report_markdown(
        run_id=run_id,
        route_correct_count=len(route_correct_ids),
        miss_count=len(tfidf_route_correct_miss_ids),
        slice_rows=slice_rows,
        win_loss_rows=win_loss_rows,
    )

    output_dir.mkdir(parents=True, exist_ok=True)
    _write_csv(output_dir / "retrieval_failure_slices.csv", slice_rows)
    _write_csv(output_dir / "retrieval_variant_win_loss.csv", win_loss_rows)
    _write_jsonl(output_dir / "retrieval_failure_examples.jsonl", examples)
    _write_jsonl(hard_candidates_path, hard_candidate_rows)
    (output_dir / "report.md").write_text(report_md, encoding="utf-8")
    manifest = {
        "schema_version": "retrieval_failure_analysis_manifest_v1",
        "run_id": run_id,
        "created_at": _utc_now(),
        "track": "doc2dial_aligned_runtime",
        "domain_set_id": "doc2dial_aligned_v1",
        "cases_path": _relative(cases_path),
        "variant_dirs": {variant: _relative(path) for variant, path in variant_dirs.items()},
        "outputs": {
            "retrieval_failure_slices": _relative(output_dir / "retrieval_failure_slices.csv"),
            "retrieval_variant_win_loss": _relative(output_dir / "retrieval_variant_win_loss.csv"),
            "retrieval_failure_examples": _relative(output_dir / "retrieval_failure_examples.jsonl"),
            "hard_candidates": _relative(hard_candidates_path),
            "report": _relative(output_dir / "report.md"),
        },
        "route_correct_count": len(route_correct_ids),
        "tfidf_route_correct_retriever_miss_count": len(tfidf_route_correct_miss_ids),
        "hard_candidate_count": len(hard_candidate_rows),
        "no_runtime_or_index_changes": True,
    }
    _write_json(output_dir / "manifest.json", manifest)
    return manifest


def _build_win_loss_rows(
    tables: dict[str, dict[str, dict[str, Any]]],
    route_correct_ids: list[str],
) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for variant_a, variant_b in WIN_LOSS_PAIRS:
        a_failures = tables[variant_a]["failure"]
        b_failures = tables[variant_b]["failure"]
        both_hit = a_only = b_only = both_miss = 0
        for case_id in route_correct_ids:
            a_hit = _is_hit(a_failures.get(case_id))
            b_hit = _is_hit(b_failures.get(case_id))
            if a_hit and b_hit:
                both_hit += 1
            elif a_hit:
                a_only += 1
            elif b_hit:
                b_only += 1
            else:
                both_miss += 1
        rows.append(
            {
                "variant_a": variant_a,
                "variant_b": variant_b,
                "route_correct_case_count": len(route_correct_ids),
                "both_hit": both_hit,
                "a_only_hit": a_only,
                "b_only_hit": b_only,
                "both_miss": both_miss,
            }
        )
    return rows


def _priority_for_bucket(slice_rows: list[dict[str, Any]], bucket: str) -> int:
    for row in slice_rows:
        if row["bucket"] == bucket:
            return int(row["case_count"])
    return 0


def _build_report_markdown(
    *,
    run_id: str,
    route_correct_count: int,
    miss_count: int,
    slice_rows: list[dict[str, Any]],
    win_loss_rows: list[dict[str, Any]],
) -> str:
    query_priority = _priority_for_bucket(slice_rows, "history_required_miss")
    search_text_priority = _priority_for_bucket(slice_rows, "metadata_missing_miss")
    depth_priority = _priority_for_bucket(slice_rows, "candidate_depth_miss")
    dense_priority = _priority_for_bucket(slice_rows, "dense_rescue")
    top_buckets = ", ".join(f"{row['bucket']}={row['case_count']}" for row in slice_rows[:5]) or "none"

    lines = [
        "# O04 Retrieval Failure Analysis",
        "",
        f"- run_id: `{run_id}`",
        f"- route_correct_cases: `{route_correct_count}`",
        f"- tfidf_route_correct_retriever_misses: `{miss_count}`",
        "- scope: selected O03 `alias_expansion` router candidate; retrieval variants are diagnostic only.",
        "- boundary: no retriever, chunk, search_text, query rewrite, or generation behavior was changed.",
        "",
        "## Top Buckets",
        "",
        top_buckets,
        "",
        "## Bucket Table",
        "",
        "| bucket | cases | share |",
        "| --- | ---: | ---: |",
    ]
    lines.extend(
        f"| `{row['bucket']}` | {row['case_count']} | {row['share_of_tfidf_route_correct_misses']} |"
        for row in slice_rows
    )
    lines.extend(
        [
            "",
            "## Win/Loss Matrix",
            "",
            "| pair | both_hit | first_only | second_only | both_miss |",
            "| --- | ---: | ---: | ---: | ---: |",
        ]
    )
    lines.extend(
        f"| `{row['variant_a']} vs {row['variant_b']}` | {row['both_hit']} | {row['a_only_hit']} | {row['b_only_hit']} | {row['both_miss']} |"
        for row in win_loss_rows
    )
    lines.extend(
        [
            "",
            "## Next Priorities",
            "",
            f"- O05 query construction priority: `{query_priority}` history-required misses.",
            f"- O06 search_text priority: `{search_text_priority}` metadata/span misses.",
            f"- O07 chunk/candidate-depth priority: `{depth_priority}` misses recoverable at top100.",
            f"- O08 hybrid/rerank priority: `{dense_priority}` sparse misses rescued by dense or hybrid.",
        ]
    )
    return "\n".join(lines) + "\n"


def run_retrieval_failure_analysis(
    *,
    cases_path: Path,
    selected_runtime_config_path: Path,
    output_dir: Path,
    run_id: str,
    hard_candidates_path: Path,
    run_variants: bool = True,
    top_k: int = 20,
    depth_top_k: int = 100,
    limit: int | None = None,
    variant_dirs: dict[str, Path] | None = None,
) -> dict[str, Any]:
    if run_variants:
        variant_dirs = ensure_runtime_variant_outputs(
            cases_path=cases_path,
            selected_runtime_config_path=selected_runtime_config_path,
            output_dir=output_dir,
            run_id=run_id,
            top_k=top_k,
            depth_top_k=depth_top_k,
            limit=limit,
        )
    if variant_dirs is None:
        raise ValueError("variant_dirs must be provided when run_variants=False")
    missing = [variant for variant in (*RETRIEVAL_VARIANTS, "tfidf_top100") if variant not in variant_dirs]
    if missing:
        raise ValueError(f"Missing variant dirs for O04 analysis: {missing}")
    return build_failure_analysis(
        cases_path=cases_path,
        variant_dirs=variant_dirs,
        output_dir=output_dir,
        run_id=run_id,
        hard_candidates_path=hard_candidates_path,
    )


def _parse_variant_dirs(values: list[str]) -> dict[str, Path]:
    output: dict[str, Path] = {}
    for value in values:
        key, sep, path = value.partition("=")
        if not sep:
            raise ValueError(f"Variant dir must use variant=path syntax: {value}")
        output[key] = repo_path(path)
    return output


def main() -> None:
    parser = argparse.ArgumentParser(description="Run O04 retrieval failure slicing.")
    parser.add_argument("--cases", default=str(DEFAULT_CASES))
    parser.add_argument("--selected-runtime-config", default=str(DEFAULT_SELECTED_ROUTER_CONFIG))
    parser.add_argument("--output-dir", default=str(DEFAULT_OUTPUT_DIR))
    parser.add_argument("--run-id", default="retrieval_failure_analysis_v1")
    parser.add_argument("--hard-candidates-out", default=str(DEFAULT_HARD_CANDIDATES))
    parser.add_argument("--top-k", type=int, default=20)
    parser.add_argument("--depth-top-k", type=int, default=100)
    parser.add_argument("--limit", type=int, default=0)
    parser.add_argument("--no-run-variants", action="store_true")
    parser.add_argument("--variant-dir", action="append", default=[])
    args = parser.parse_args()

    variant_dirs = _parse_variant_dirs(args.variant_dir) if args.variant_dir else None
    manifest = run_retrieval_failure_analysis(
        cases_path=repo_path(args.cases),
        selected_runtime_config_path=repo_path(args.selected_runtime_config),
        output_dir=repo_path(args.output_dir),
        run_id=args.run_id,
        hard_candidates_path=repo_path(args.hard_candidates_out),
        run_variants=not args.no_run_variants,
        top_k=args.top_k,
        depth_top_k=args.depth_top_k,
        limit=args.limit or None,
        variant_dirs=variant_dirs,
    )
    print(json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
