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


TRACK = "doc2dial_aligned_runtime"
DOMAIN_SET_ID = "doc2dial_aligned_v1"
DEFAULT_CASES = REPO_ROOT / "data" / "eval" / "doc2dial_gold_retrieval_validation_v1.jsonl"
DEFAULT_RUNTIME_CONFIG = (
    REPO_ROOT
    / "reports"
    / "experiments"
    / "optimization"
    / "router_tuning_v1"
    / "candidate_configs"
    / "alias_expansion"
    / "runtime.yaml"
)
DEFAULT_O04_EXAMPLES = (
    REPO_ROOT
    / "reports"
    / "experiments"
    / "optimization"
    / "retrieval_failure_analysis_v1"
    / "retrieval_failure_examples.jsonl"
)
DEFAULT_OUTPUT_DIR = REPO_ROOT / "reports" / "experiments" / "optimization" / "search_text_field_ablation_v1"
SEARCH_TEXT_VARIANTS = (
    "baseline_search_text",
    "title_heading_augmented",
    "neighbor_heading_augmented",
    "metadata_augmented",
    "field_weighted_title",
    "policy_phrase_augmented",
)
DOMAIN_POLICY_PHRASES = {
    "dmv": ("driver license", "vehicle registration", "address change", "insurance lapse", "title certificate"),
    "ssa": ("Social Security", "SSI", "retirement benefits", "Medicare Part B", "survivor benefits"),
    "studentaid": ("FAFSA", "federal student aid", "student loan", "Loan Simulator", "loan discharge"),
    "va": ("Veterans Affairs", "VA health care", "VADIP", "service-connected disability", "education benefits"),
}
SUMMARY_METRICS = (
    "oracle_span_hit_at_20",
    "aligned_runtime_span_hit_at_20",
    "gold_chunk_coverage_rate",
    "empty_result_rate",
    "route_accuracy",
    "span_hit_at_20_given_route_correct",
)


def _utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def repo_path(path: str | Path) -> Path:
    candidate = Path(path)
    return candidate if candidate.is_absolute() else REPO_ROOT / candidate


def _relative(path: Path) -> str:
    try:
        return str(path.resolve().relative_to(REPO_ROOT.resolve())).replace("\\", "/")
    except ValueError:
        return str(path)


def _write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True), encoding="utf-8")


def _write_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if not rows:
        path.write_text("", encoding="utf-8")
        return
    keys = sorted({key for row in rows for key in row})
    preferred = [
        "variant",
        "selected",
        "oracle_gate",
        *SUMMARY_METRICS,
        "fields_added",
        "fields_forbidden",
        "selection_notes",
    ]
    fieldnames = [key for key in preferred if key in keys]
    fieldnames.extend(key for key in keys if key not in set(fieldnames))
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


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


def _read_jsonl(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def _write_jsonl(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as handle:
        for row in rows:
            handle.write(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n")


def _metric_index(report: dict[str, Any]) -> dict[str, float]:
    return {str(row["metric_name"]): float(row["value"]) for row in report.get("metrics", [])}


def transform_chunk_row(row: dict[str, Any], variant: str, *, previous_row: dict[str, Any] | None = None, next_row: dict[str, Any] | None = None) -> dict[str, Any]:
    if variant not in SEARCH_TEXT_VARIANTS:
        raise ValueError(f"Unsupported search_text variant: {variant}")
    output = dict(row)
    title = str(row.get("title", ""))
    section = str(row.get("section", ""))
    doc_id = str(row.get("doc_id", ""))
    domain = str(row.get("domain", ""))
    source = str(row.get("source", ""))
    tags = [str(item) for item in row.get("tags", []) or []]
    content = str(row.get("content", ""))

    if variant == "baseline_search_text":
        return output
    if variant == "title_heading_augmented":
        output["content"] = "\n".join(part for part in (title, section, content) if part)
        output["tags"] = [*tags, title, section]
    elif variant == "neighbor_heading_augmented":
        neighbor_parts = []
        for neighbor in (previous_row, next_row):
            if neighbor and str(neighbor.get("doc_id", "")) == doc_id:
                neighbor_parts.extend([str(neighbor.get("title", "")), str(neighbor.get("section", ""))])
        output["content"] = "\n".join(part for part in [*neighbor_parts, content] if part)
        output["tags"] = [*tags, *neighbor_parts]
    elif variant == "metadata_augmented":
        output["content"] = "\n".join(part for part in (content, doc_id, source, domain, " ".join(tags)) if part)
        output["tags"] = [*tags, doc_id, domain]
    elif variant == "field_weighted_title":
        weighted = " ".join(part for part in (title, section, title, section, title) if part)
        output["content"] = "\n".join(part for part in (weighted, content) if part)
        output["tags"] = [*tags, title, section, title, section]
    elif variant == "policy_phrase_augmented":
        phrases = " ".join(DOMAIN_POLICY_PHRASES.get(domain, ()))
        output["content"] = "\n".join(part for part in (content, phrases) if part)
        output["tags"] = [*tags, *DOMAIN_POLICY_PHRASES.get(domain, ())]
    return output


def _build_variant_chunks(*, source_path: Path, target_path: Path, variant: str) -> None:
    rows = _read_jsonl(source_path)
    output: list[dict[str, Any]] = []
    for index, row in enumerate(rows):
        previous_row = rows[index - 1] if index > 0 else None
        next_row = rows[index + 1] if index + 1 < len(rows) else None
        output.append(transform_chunk_row(row, variant, previous_row=previous_row, next_row=next_row))
    _write_jsonl(target_path, output)


def prepare_search_text_runtime_config(
    *,
    variant: str,
    base_runtime_config_path: Path,
    output_dir: Path,
) -> Path:
    if variant not in SEARCH_TEXT_VARIANTS:
        raise ValueError(f"Unsupported search_text variant: {variant}")
    base_payload = _load_yaml(base_runtime_config_path)
    source_domain_dir = repo_path(str(base_payload.get("domain_config_dir", "configs/domains_doc2dial_runtime")))
    candidate_dir = output_dir / "candidate_indexes" / variant
    domain_config_dir = candidate_dir / "domains"
    chunk_root = candidate_dir / "knowledge"
    domain_config_dir.mkdir(parents=True, exist_ok=True)

    for source_domain_config in sorted(source_domain_dir.glob("*.yaml")):
        payload = _load_yaml(source_domain_config)
        domain_id = str(payload["domain_id"])
        target_domain_dir = chunk_root / domain_id
        target_domain_dir.mkdir(parents=True, exist_ok=True)
        target_paths: list[str] = []
        for source in payload.get("knowledge_source_paths", []) or []:
            source_path = repo_path(str(source))
            target_path = target_domain_dir / source_path.name
            if variant == "baseline_search_text":
                shutil.copy2(source_path, target_path)
            else:
                _build_variant_chunks(source_path=source_path, target_path=target_path, variant=variant)
            target_paths.append(_path_for_config(target_path))
        payload["knowledge_source_paths"] = target_paths
        _dump_yaml(domain_config_dir / source_domain_config.name, payload)

    runtime_payload = dict(base_payload)
    runtime_payload["domain_config_dir"] = _path_for_config(domain_config_dir)
    runtime_payload["embedding_backend"] = "tfidf"
    runtime_payload["retrieval_variant"] = ""
    runtime_payload["rerank_backend"] = "none"
    runtime_path = candidate_dir / "runtime.yaml"
    _dump_yaml(runtime_path, runtime_payload)
    return runtime_path


def _run_variant(
    *,
    variant: str,
    cases_path: Path,
    runtime_config_path: Path,
    output_dir: Path,
    run_id: str,
    top_k: int,
    limit: int | None,
) -> dict[str, Any]:
    return run_aligned_runtime_retrieval(
        cases_path=cases_path,
        runtime_config_path=runtime_config_path,
        output_dir=output_dir / "runtime_variants" / variant,
        run_id=f"{run_id}_{variant}",
        top_k=top_k,
        limit=limit,
        retrieval_variant="tfidf",
        result_type="diagnostic",
    )


def _details(path: Path) -> list[dict[str, Any]]:
    return _read_jsonl(path / "details.jsonl")


def _o04_bucket_ids(path: Path) -> dict[str, set[str]]:
    output: dict[str, set[str]] = {}
    if not path.exists():
        return output
    for row in load_jsonl(path):
        case_id = str(row["case_id"])
        for bucket in row.get("failure_buckets", []) or []:
            output.setdefault(str(bucket), set()).add(case_id)
    return output


def _rate(rows: list[dict[str, Any]], key: str) -> float:
    return round(sum(1 for row in rows if row.get(key)) / (len(rows) or 1), 6)


def _per_domain_rows(variant: str, details: list[dict[str, Any]]) -> list[dict[str, Any]]:
    output: list[dict[str, Any]] = []
    for domain in sorted({str(row.get("gold_domain", "")) for row in details}):
        selected = [row for row in details if str(row.get("gold_domain", "")) == domain]
        output.append(
            {
                "variant": variant,
                "domain": domain,
                "case_count": len(selected),
                "oracle_hit_at_20": _rate(selected, "oracle_hit_at_20"),
                "routed_hit_at_20": _rate(selected, "routed_hit_at_20"),
            }
        )
    return output


def _per_bucket_rows(variant: str, details: list[dict[str, Any]], bucket_ids: dict[str, set[str]]) -> list[dict[str, Any]]:
    by_id = {str(row["case_id"]): row for row in details}
    output: list[dict[str, Any]] = []
    for bucket, ids in sorted(bucket_ids.items()):
        selected = [by_id[case_id] for case_id in ids if case_id in by_id]
        if not selected:
            continue
        output.append(
            {
                "variant": variant,
                "bucket": bucket,
                "case_count": len(selected),
                "oracle_hit_at_20": _rate(selected, "oracle_hit_at_20"),
                "routed_hit_at_20": _rate(selected, "routed_hit_at_20"),
            }
        )
    return output


def _fields_added(variant: str) -> str:
    return {
        "baseline_search_text": "none",
        "title_heading_augmented": "title, section, title/section tags",
        "neighbor_heading_augmented": "previous/next title and section from same doc",
        "metadata_augmented": "doc_id, source, domain, existing tags",
        "field_weighted_title": "repeated title and section",
        "policy_phrase_augmented": "domain policy phrases from configured public-service domain vocabulary",
    }[variant]


def _select_variant(rows: dict[str, dict[str, Any]]) -> dict[str, Any]:
    baseline = rows["baseline_search_text"]
    eligible = [
        row
        for name, row in rows.items()
        if name != "baseline_search_text"
        and float(row["oracle_span_hit_at_20"]) > float(baseline["oracle_span_hit_at_20"])
        and float(row["gold_chunk_coverage_rate"]) >= float(baseline["gold_chunk_coverage_rate"])
        and float(row["empty_result_rate"]) <= float(baseline["empty_result_rate"])
        and float(row["aligned_runtime_span_hit_at_20"]) >= float(baseline["aligned_runtime_span_hit_at_20"])
    ]
    if not eligible:
        selected = baseline
        reason = "No non-baseline search_text variant passed oracle and routed minimum gates."
    else:
        selected = max(
            eligible,
            key=lambda row: (
                float(row["aligned_runtime_span_hit_at_20"]),
                float(row["oracle_span_hit_at_20"]),
                float(row["span_hit_at_20_given_route_correct"]),
            ),
        )
        reason = "Best non-baseline search_text variant passed oracle and routed minimum gates."
    return {
        "selected_search_text_variant": selected["variant"],
        "fields_added": selected["fields_added"],
        "fields_forbidden": "gold labels, generated answers, reference answers, hidden labels",
        "oracle_gain": round(
            float(selected["oracle_span_hit_at_20"]) - float(baseline["oracle_span_hit_at_20"]),
            6,
        ),
        "routed_gain": round(
            float(selected["aligned_runtime_span_hit_at_20"]) - float(baseline["aligned_runtime_span_hit_at_20"]),
            6,
        ),
        "selection_reason": reason,
        "default_runtime_changed": False,
    }


def _aggregate_metric_rows(rows: list[dict[str, Any]], comparison_path: Path) -> list[dict[str, Any]]:
    metrics: list[dict[str, Any]] = []
    for row in rows:
        variant = str(row["variant"])
        for metric in SUMMARY_METRICS:
            metrics.append(
                {
                    "layer": "E2 Retrieval",
                    "metric_name": f"{variant}.{metric}",
                    "value": float(row.get(metric, 0.0)),
                    "metric_type": "gate" if metric in {"oracle_span_hit_at_20", "aligned_runtime_span_hit_at_20"} else "diagnostic",
                    "gate_status": "not_configured",
                    "threshold": None,
                    "blocking_level": "warning"
                    if metric in {"oracle_span_hit_at_20", "aligned_runtime_span_hit_at_20"}
                    else "info",
                    "owner_layer": "retrieval",
                    "source_path": _relative(comparison_path),
                    "notes": "O06 search_text field ablation; gold labels, chunk boundaries, query variant, router, and generation unchanged.",
                }
            )
    return metrics


def _dataset_composition(cases: list[dict[str, Any]]) -> dict[str, Any]:
    return {
        "case_count": len(cases),
        "domains": dict(sorted(Counter(str(row.get("domain", "")) for row in cases).items())),
        "splits": dict(sorted(Counter(str(row.get("split", "")) for row in cases).items())),
        "construction_methods": {"dataset_native": len(cases)},
        "label_strengths": {"gold_span": len(cases)},
        "class_distribution": dict(sorted(Counter(str(row.get("case_category", "")) for row in cases).items())),
        "heldout_or_hidden_involved": False,
    }


def run_search_text_field_ablation(
    *,
    cases_path: Path,
    runtime_config_path: Path,
    output_dir: Path,
    run_id: str,
    variants: list[str],
    o04_examples_path: Path,
    top_k: int = 20,
    limit: int | None = None,
) -> dict[str, Any]:
    unknown = sorted(set(variants) - set(SEARCH_TEXT_VARIANTS))
    if unknown:
        raise ValueError(f"Unsupported search_text variants: {unknown}")
    if "baseline_search_text" not in variants:
        variants = ["baseline_search_text", *variants]
    cases = load_jsonl(cases_path)
    if limit is not None:
        cases = cases[:limit]
    rows_by_variant: dict[str, dict[str, Any]] = {}
    per_domain: list[dict[str, Any]] = []
    per_bucket: list[dict[str, Any]] = []
    bucket_ids = _o04_bucket_ids(o04_examples_path)

    for variant in variants:
        candidate_runtime = prepare_search_text_runtime_config(
            variant=variant,
            base_runtime_config_path=runtime_config_path,
            output_dir=output_dir,
        )
        report = _run_variant(
            variant=variant,
            cases_path=cases_path,
            runtime_config_path=candidate_runtime,
            output_dir=output_dir,
            run_id=run_id,
            top_k=top_k,
            limit=limit,
        )
        metrics = _metric_index(report)
        details = _details(output_dir / "runtime_variants" / variant)
        row = {
            "variant": variant,
            "oracle_span_hit_at_20": round(metrics.get("oracle_span_hit_at_20", 0.0), 6),
            "aligned_runtime_span_hit_at_20": round(metrics.get("aligned_runtime_span_hit_at_20", 0.0), 6),
            "gold_chunk_coverage_rate": round(metrics.get("gold_chunk_coverage_rate", 0.0), 6),
            "empty_result_rate": round(metrics.get("empty_result_rate", 0.0), 6),
            "route_accuracy": round(metrics.get("route_accuracy", 0.0), 6),
            "span_hit_at_20_given_route_correct": round(metrics.get("span_hit_at_20_given_route_correct", 0.0), 6),
            "fields_added": _fields_added(variant),
            "fields_forbidden": "gold labels; generated answers; reference answers; hidden labels",
            "runtime_config_path": _relative(candidate_runtime),
        }
        rows_by_variant[variant] = row
        per_domain.extend(_per_domain_rows(variant, details))
        per_bucket.extend(_per_bucket_rows(variant, details, bucket_ids))

    selected = _select_variant(rows_by_variant)
    comparison_rows = [rows_by_variant[variant] for variant in variants]
    baseline = rows_by_variant["baseline_search_text"]
    for row in comparison_rows:
        row["selected"] = row["variant"] == selected["selected_search_text_variant"]
        row["oracle_gate"] = (
            "pass"
            if row["variant"] == "baseline_search_text"
            or (
                float(row["oracle_span_hit_at_20"]) > float(baseline["oracle_span_hit_at_20"])
                and float(row["aligned_runtime_span_hit_at_20"]) >= float(baseline["aligned_runtime_span_hit_at_20"])
            )
            else "fail"
        )
        row["selection_notes"] = selected["selection_reason"] if row["selected"] else ""

    output_dir.mkdir(parents=True, exist_ok=True)
    comparison_path = output_dir / "comparison.csv"
    per_domain_path = output_dir / "per_domain_comparison.csv"
    per_bucket_path = output_dir / "per_bucket_comparison.csv"
    selected_path = output_dir / "selected_search_text_variant.md"
    report_path = output_dir / "report.json"
    manifest_path = output_dir / "manifest.json"
    _write_csv(comparison_path, comparison_rows)
    _write_csv(per_domain_path, per_domain)
    _write_csv(per_bucket_path, per_bucket)
    selected_path.write_text(
        "\n".join(
            [
                "# Selected Search Text Variant",
                "",
                f"- selected_search_text_variant: `{selected['selected_search_text_variant']}`",
                f"- fields_added: {selected['fields_added']}",
                f"- fields_forbidden: {selected['fields_forbidden']}",
                f"- oracle_gain: `{selected['oracle_gain']}`",
                f"- routed_gain: `{selected['routed_gain']}`",
                f"- default_runtime_changed: `{str(selected['default_runtime_changed']).lower()}`",
                f"- selection_reason: {selected['selection_reason']}",
                "",
            ]
        ),
        encoding="utf-8",
    )

    manifest = {
        "schema_version": "eval_run_manifest_v1",
        "run_id": run_id,
        "created_at": _utc_now(),
        "result_type": "formal",
        "track": TRACK,
        "domain_set_id": DOMAIN_SET_ID,
        "runtime_profile": "doc2dial_aligned_search_text_field_ablation_v1",
        "case_set_id": cases_path.stem,
        "case_source_path": _relative(cases_path),
        "runtime_config_path": _relative(runtime_config_path),
        "variants": variants,
        "selected_search_text_variant": selected["selected_search_text_variant"],
        "default_runtime_changed": False,
        "output_paths": {
            "comparison": _relative(comparison_path),
            "per_domain_comparison": _relative(per_domain_path),
            "per_bucket_comparison": _relative(per_bucket_path),
            "selected_search_text_variant": _relative(selected_path),
            "report": _relative(report_path),
        },
        "notes": {
            "candidate_indexes_are_temporary": True,
            "gold_labels_changed": False,
            "chunk_boundaries_changed": False,
            "query_variant_changed": False,
            "generation_used": False,
        },
    }
    _write_json(manifest_path, manifest)
    report = {
        "schema_version": "eval_report_v1",
        "report_id": f"{run_id}_report",
        "run_id": run_id,
        "created_at": _utc_now(),
        "result_type": "formal",
        "track": TRACK,
        "domain_set_id": DOMAIN_SET_ID,
        "runtime_profile": "doc2dial_aligned_search_text_field_ablation_v1",
        "domain_config_dir": "candidate_specific",
        "case_set_id": cases_path.stem,
        "case_source_path": _relative(cases_path),
        "prediction_path": "variant_specific",
        "trace_path": "not_applicable",
        "score_path": "variant_specific",
        "details_path": "variant_specific",
        "report_source_path": _relative(report_path),
        "dataset_composition": _dataset_composition(cases),
        "metrics": _aggregate_metric_rows(comparison_rows, comparison_path),
        "selected_search_text_variant": selected,
        "failure_slices": [],
        "claim_boundary": {
            "allowed_claims": [
                "Search_text field candidates were evaluated with temporary variant indexes.",
                "Gold doc_id/span_ids, chunk boundaries, query construction, router, reranker, and generation were unchanged.",
            ],
            "disallowed_claims": [
                "Default knowledge files were modified.",
                "Generated answers or reference answers were added to search_text.",
                "Generation quality improved.",
            ],
        },
        "ingestion": {
            "ingestion_status": "ready_for_scorecard_ingestion",
            "scorecard_namespace": "aligned_main",
            "required_fields_present": True,
            "rejection_reasons": [],
        },
    }
    _write_json(report_path, report)
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description="Run O06 search_text field ablation.")
    parser.add_argument("--cases", default=str(DEFAULT_CASES))
    parser.add_argument("--runtime-config", default=str(DEFAULT_RUNTIME_CONFIG))
    parser.add_argument("--output-dir", default=str(DEFAULT_OUTPUT_DIR))
    parser.add_argument("--run-id", default="search_text_field_ablation_v1")
    parser.add_argument("--variants", nargs="+", default=list(SEARCH_TEXT_VARIANTS), choices=list(SEARCH_TEXT_VARIANTS))
    parser.add_argument("--o04-examples", default=str(DEFAULT_O04_EXAMPLES))
    parser.add_argument("--top-k", type=int, default=20)
    parser.add_argument("--limit", type=int, default=0)
    args = parser.parse_args()

    report = run_search_text_field_ablation(
        cases_path=repo_path(args.cases),
        runtime_config_path=repo_path(args.runtime_config),
        output_dir=repo_path(args.output_dir),
        run_id=args.run_id,
        variants=list(args.variants),
        o04_examples_path=repo_path(args.o04_examples),
        top_k=args.top_k,
        limit=args.limit or None,
    )
    selected = report["selected_search_text_variant"]
    print(
        json.dumps(
            {
                "report": report["report_source_path"],
                "selected_search_text_variant": selected["selected_search_text_variant"],
                "oracle_gain": selected["oracle_gain"],
                "routed_gain": selected["routed_gain"],
                "selection_reason": selected["selection_reason"],
            },
            ensure_ascii=False,
            indent=2,
            sort_keys=True,
        )
    )


if __name__ == "__main__":
    main()
