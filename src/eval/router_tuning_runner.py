from __future__ import annotations

import argparse
import csv
import json
import shutil
from collections.abc import Iterable
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import yaml

from src.eval.aligned_router_eval_dataset import (
    DOMAIN_SET_ID,
    TRACK,
    load_jsonl,
    repo_path,
    validate_router_cases,
    write_json,
    write_jsonl,
)
from src.eval.aligned_router_eval_runner import (
    _dataset_composition,
    _git_sha,
    _relative,
    run_aligned_router_eval,
)
from src.eval.aligned_runtime_retrieval_runner import run_aligned_runtime_retrieval
from src.runtime.config_loader import REPO_ROOT


DEFAULT_OUTPUT_DIR = REPO_ROOT / "reports" / "experiments" / "optimization" / "router_tuning_v1"
DEFAULT_ROUTER_CASES = REPO_ROOT / "data" / "eval" / "aligned_router_eval_dev_v1.jsonl"
DEFAULT_RETRIEVAL_CASES = REPO_ROOT / "data" / "eval" / "doc2dial_gold_retrieval_validation_v1.jsonl"
DEFAULT_RUNTIME_CONFIG = REPO_ROOT / "configs" / "runtime" / "doc2dial_aligned.yaml"
DEFAULT_REGRESSION_CANDIDATES = REPO_ROOT / "data" / "eval" / "router_boundary_regression_candidate_v1.jsonl"
O01_FAILURE_EXAMPLES = (
    REPO_ROOT
    / "reports"
    / "experiments"
    / "optimization"
    / "router_failure_analysis_v1"
    / "router_failure_examples.jsonl"
)

ROUTER_METRICS = (
    "aligned_domain_accuracy",
    "aligned_top2_recall",
    "aligned_fallback_abstain_rate",
    "aligned_cross_domain_misroute_rate",
    "aligned_context_domain_accuracy",
    "aligned_boundary_fallback_accuracy",
)
RETRIEVAL_METRICS = (
    "aligned_runtime_span_hit_at_20",
    "route_accuracy",
    "span_hit_at_20_given_route_correct",
    "oracle_span_hit_at_20",
    "routed_minus_oracle_gap",
)
CANDIDATE_DEFINITIONS: dict[str, dict[str, Any]] = {
    "baseline": {
        "description": "Current keyword_tfidf router, TF-IDF router profiles, threshold 0.35.",
        "profile_alias_expansion": False,
        "router_confidence_threshold": None,
    },
    "alias_expansion": {
        "description": "Add O01-derived domain aliases and profile examples in a candidate domain config copy.",
        "profile_alias_expansion": True,
        "router_confidence_threshold": None,
    },
    "threshold_0_25": {
        "description": "Lower threshold to test whether D02 loses correct low-confidence routes.",
        "profile_alias_expansion": False,
        "router_confidence_threshold": 0.25,
    },
    "threshold_0_45": {
        "description": "Raise threshold to test boundary/fallback gains under D01.",
        "profile_alias_expansion": False,
        "router_confidence_threshold": 0.45,
    },
    "threshold_0_55": {
        "description": "Higher fallback threshold candidate; expected to stress D02 route loss.",
        "profile_alias_expansion": False,
        "router_confidence_threshold": 0.55,
    },
    "alias_threshold_0_25": {
        "description": "Alias expansion plus lower threshold for D02 route-loss diagnosis.",
        "profile_alias_expansion": True,
        "router_confidence_threshold": 0.25,
    },
    "alias_threshold_0_45": {
        "description": "Alias expansion plus higher threshold for boundary fallback diagnosis.",
        "profile_alias_expansion": True,
        "router_confidence_threshold": 0.45,
    },
}

PROFILE_ALIAS_ADDITIONS: dict[str, dict[str, tuple[str, ...]]] = {
    "dmv": {
        "routing_keywords": (
            "REAL ID",
            "out of state license",
            "registration sticker",
            "license plate",
            "vehicle title",
            "driver record",
            "suspension notice",
        ),
        "routing_examples": (
            "I moved from another state and need to transfer my driver license.",
            "What documents do I need for a REAL ID or DMV license renewal?",
        ),
        "domain_boundary_hints": (
            "Terms about license plates, vehicle titles, road tests, and REAL ID usually indicate DMV.",
        ),
    },
    "ssa": {
        "routing_keywords": (
            "spouse benefits",
            "ex-spouse",
            "family member benefits",
            "benefits you may be due",
            "Medicare Part B at 65",
            "Special Enrollment Period",
            "higher monthly premium",
            "Medicare only",
            "apply for Medicare",
        ),
        "routing_examples": (
            "Are there Social Security benefits for a spouse or ex-spouse?",
            "Should I sign up for Medicare Part B at 65 through Social Security?",
        ),
        "domain_boundary_hints": (
            "Doc2Dial SSA contains Medicare enrollment timing when the source document is Social Security Administration.",
        ),
    },
    "studentaid": {
        "routing_keywords": (
            "Loan Simulator",
            "FSA process",
            "Help Us Build This Tool",
            "federal loan simulator",
            "borrower defense",
            "administrative forbearance",
            "loan feedback",
            "share the Loan Simulator",
        ),
        "routing_examples": (
            "How do I get accurate results from the Loan Simulator?",
            "Where can I send feedback about a Federal Student Aid tool?",
        ),
        "domain_boundary_hints": (
            "Loan Simulator, FSA tools, federal loan feedback, and borrower-defense terms indicate StudentAid.",
        ),
    },
    "va": {
        "routing_keywords": (
            "VA Dental Insurance Program",
            "VADIP",
            "dental insurance",
            "working denture",
            "working set of teeth",
            "VA health care",
            "CHAMPVA",
            "veteran pension",
            "service connected condition",
            "veteran life insurance",
        ),
        "routing_examples": (
            "Can I buy dental insurance through VADIP if I am signed up for VA health care?",
            "What should I know about VA dental care and dentures?",
        ),
        "domain_boundary_hints": (
            "VADIP, VA dental care, dentures, CHAMPVA, and service-connected condition terms indicate Veterans Affairs.",
        ),
    },
}


def _utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def _metric_index(report: dict[str, Any]) -> dict[str, float]:
    return {str(row["metric_name"]): float(row["value"]) for row in report.get("metrics", [])}


def _write_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if not rows:
        path.write_text("", encoding="utf-8")
        return
    keys = sorted({key for row in rows for key in row})
    preferred = [
        "candidate",
        "run_id",
        "description",
        "router_config_path",
        "domain_config_dir",
        "router_confidence_threshold",
        "profile_alias_expansion",
        "d01_minimum_gate",
        "d02_minimum_gate",
        "selectable",
        "selected",
        "router_all_case_accuracy",
        *ROUTER_METRICS,
        *(f"d02_{name}" for name in RETRIEVAL_METRICS),
        "notes",
    ]
    fieldnames = [key for key in preferred if key in keys]
    fieldnames.extend(key for key in keys if key not in set(fieldnames))
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def _dump_yaml(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        yaml.safe_dump(payload, allow_unicode=True, sort_keys=False),
        encoding="utf-8",
    )


def _load_yaml(path: Path) -> dict[str, Any]:
    return yaml.safe_load(path.read_text(encoding="utf-8")) or {}


def _path_for_config(path: Path) -> str:
    try:
        return str(path.resolve().relative_to(REPO_ROOT.resolve())).replace("\\", "/")
    except ValueError:
        return str(path.resolve())


def _append_unique(items: Iterable[Any], additions: Iterable[str]) -> list[str]:
    output = [str(item) for item in items]
    seen = {item.lower() for item in output}
    for addition in additions:
        normalized = addition.lower()
        if normalized in seen:
            continue
        output.append(addition)
        seen.add(normalized)
    return output


def _copy_domain_config_dir(source_dir: Path, target_dir: Path) -> None:
    target_dir.mkdir(parents=True, exist_ok=True)
    for source_path in sorted(source_dir.glob("*.yaml")):
        shutil.copy2(source_path, target_dir / source_path.name)


def apply_profile_alias_expansion(domain_config_dir: Path) -> None:
    for domain_id, additions in PROFILE_ALIAS_ADDITIONS.items():
        path = domain_config_dir / f"{domain_id}.yaml"
        if not path.exists():
            raise FileNotFoundError(f"Missing domain config for alias expansion: {path}")
        payload = _load_yaml(path)
        for field in ("routing_keywords", "routing_examples", "domain_boundary_hints"):
            payload[field] = _append_unique(payload.get(field, []) or [], additions.get(field, ()))
        _dump_yaml(path, payload)


def prepare_candidate_config(
    *,
    candidate: str,
    base_runtime_config_path: Path,
    output_dir: Path,
) -> Path:
    if candidate not in CANDIDATE_DEFINITIONS:
        raise ValueError(f"Unsupported router tuning candidate: {candidate}")
    definition = CANDIDATE_DEFINITIONS[candidate]
    base_payload = _load_yaml(base_runtime_config_path)
    candidate_dir = output_dir / "candidate_configs" / candidate
    runtime_path = candidate_dir / "runtime.yaml"
    runtime_payload = dict(base_payload)

    if bool(definition["profile_alias_expansion"]):
        source_domain_dir = repo_path(str(base_payload.get("domain_config_dir", "configs/domains_doc2dial_runtime")))
        domain_dir = candidate_dir / "domains"
        _copy_domain_config_dir(source_domain_dir, domain_dir)
        apply_profile_alias_expansion(domain_dir)
        runtime_payload["domain_config_dir"] = _path_for_config(domain_dir)

    threshold = definition.get("router_confidence_threshold")
    if threshold is not None:
        runtime_payload["router_confidence_threshold"] = float(threshold)

    runtime_payload["router_backend"] = "keyword_tfidf"
    runtime_payload["router_embedding_backend"] = "tfidf"
    runtime_payload["router_sentence_transformer_model"] = ""
    runtime_payload["agent_backend"] = "native"
    runtime_payload["response_mode"] = "template"
    runtime_payload["rerank_backend"] = "none"
    _dump_yaml(runtime_path, runtime_payload)
    return runtime_path


def _details_all_case_accuracy(details_path: Path) -> float:
    rows = [json.loads(line) for line in details_path.read_text(encoding="utf-8").splitlines() if line.strip()]
    if not rows:
        return 1.0
    return round(sum(1 for row in rows if row.get("domain_ok")) / len(rows), 6)


def _candidate_row(
    *,
    candidate: str,
    run_id: str,
    runtime_config_path: Path,
    router_report: dict[str, Any],
    all_case_accuracy: float,
) -> dict[str, Any]:
    definition = CANDIDATE_DEFINITIONS[candidate]
    values = _metric_index(router_report)
    return {
        "candidate": candidate,
        "run_id": run_id,
        "description": definition["description"],
        "router_config_path": _relative(runtime_config_path),
        "domain_config_dir": router_report.get("domain_config_dir", ""),
        "router_confidence_threshold": definition.get("router_confidence_threshold") or 0.35,
        "profile_alias_expansion": bool(definition["profile_alias_expansion"]),
        "router_all_case_accuracy": all_case_accuracy,
        **{metric: round(values.get(metric, 0.0), 6) for metric in ROUTER_METRICS},
    }


def _passes_router_minimum(row: dict[str, Any], baseline: dict[str, Any]) -> bool:
    epsilon = 1e-12
    return (
        float(row["router_all_case_accuracy"]) + epsilon >= float(baseline["router_all_case_accuracy"])
        and float(row["aligned_domain_accuracy"]) + epsilon >= float(baseline["aligned_domain_accuracy"])
        and float(row["aligned_fallback_abstain_rate"]) + epsilon
        >= float(baseline["aligned_fallback_abstain_rate"])
        and float(row["aligned_boundary_fallback_accuracy"]) + epsilon
        >= float(baseline["aligned_boundary_fallback_accuracy"])
        and float(row["aligned_cross_domain_misroute_rate"])
        <= float(baseline["aligned_cross_domain_misroute_rate"]) + epsilon
        and float(row["aligned_top2_recall"]) + epsilon >= float(baseline["aligned_top2_recall"])
    )


def _passes_d02_minimum(row: dict[str, Any], baseline: dict[str, Any]) -> bool:
    if "d02_aligned_runtime_span_hit_at_20" not in row:
        return False
    epsilon = 1e-12
    return (
        float(row["d02_aligned_runtime_span_hit_at_20"]) + epsilon
        >= float(baseline["d02_aligned_runtime_span_hit_at_20"])
        and float(row["d02_route_accuracy"]) + epsilon >= float(baseline["d02_route_accuracy"])
    )


def _selection_score(row: dict[str, Any]) -> tuple[float, float, float, float, float]:
    return (
        float(row.get("d02_aligned_runtime_span_hit_at_20", 0.0)),
        float(row.get("aligned_domain_accuracy", 0.0)),
        -float(row.get("aligned_cross_domain_misroute_rate", 1.0)),
        float(row.get("aligned_boundary_fallback_accuracy", 0.0)),
        float(row.get("aligned_top2_recall", 0.0)),
    )


def _run_d02_for_candidate(
    *,
    candidate: str,
    run_id: str,
    retrieval_cases_path: Path,
    runtime_config_path: Path,
    output_dir: Path,
    top_k: int,
    limit: int | None,
) -> dict[str, float]:
    report = run_aligned_runtime_retrieval(
        cases_path=retrieval_cases_path,
        runtime_config_path=runtime_config_path,
        output_dir=output_dir / candidate / "d02_runtime_tfidf",
        run_id=f"{run_id}_{candidate}_d02_tfidf",
        top_k=top_k,
        limit=limit,
        retrieval_variant="tfidf",
        result_type="diagnostic",
    )
    values = _metric_index(report)
    return {f"d02_{metric}": round(values.get(metric, 0.0), 6) for metric in RETRIEVAL_METRICS}


def _copy_regression_candidates(
    *,
    source_cases_path: Path,
    failure_examples_path: Path,
    output_path: Path,
    data_eval_path: Path,
) -> list[dict[str, Any]]:
    if not failure_examples_path.exists():
        write_jsonl(output_path, [])
        write_jsonl(data_eval_path, [])
        return []

    case_index = {str(row["case_id"]): row for row in load_jsonl(source_cases_path)}
    failure_examples = load_jsonl(failure_examples_path)
    rows: list[dict[str, Any]] = []
    for example in failure_examples:
        source_case_id = str(example.get("case_id", ""))
        source_case = case_index.get(source_case_id)
        if source_case is None:
            continue
        candidate_case = dict(source_case)
        candidate_case["case_id"] = f"router_regression_candidate_{source_case_id}"
        candidate_case["parent_case_id"] = source_case_id
        candidate_case["allowed_use"] = ["diagnostic_regression"]
        candidate_case["forbidden_use"] = ["training", "hidden"]
        candidate_case["split"] = "dev_regression_candidate"
        candidate_case["notes"] = (
            "Transparent regression candidate derived from O01 router failure analysis; "
            "not training data and not a hidden set."
        )
        candidate_case["regression_origin"] = {
            "source_stage": "O01_router_failure_analysis",
            "source_case_id": source_case_id,
            "failure_tag": example.get("failure_tag", ""),
            "expected_domain": example.get("expected_domain", ""),
            "predicted_domain": example.get("predicted_domain", ""),
            "top2_contains_gold": bool(example.get("top2_contains_gold", False)),
        }
        rows.append(candidate_case)

    write_jsonl(output_path, rows)
    write_jsonl(data_eval_path, rows)
    return rows


def _aggregate_metric_rows(*, rows: list[dict[str, Any]], comparison_path: Path) -> list[dict[str, Any]]:
    metrics: list[dict[str, Any]] = []
    for row in rows:
        candidate = str(row["candidate"])
        for metric in ROUTER_METRICS:
            metrics.append(
                {
                    "layer": "E1 Router",
                    "metric_name": f"{candidate}.{metric}",
                    "value": float(row.get(metric, 0.0)),
                    "metric_type": "gate" if metric == "aligned_domain_accuracy" else "diagnostic",
                    "gate_status": "not_configured",
                    "threshold": None,
                    "blocking_level": "warning" if metric == "aligned_domain_accuracy" else "info",
                    "owner_layer": "router",
                    "source_path": _relative(comparison_path),
                    "notes": "O03 router candidate comparison; retrieval and generation are not changed.",
                }
            )
        for metric in RETRIEVAL_METRICS:
            key = f"d02_{metric}"
            if key not in row:
                continue
            metrics.append(
                {
                    "layer": "E2 Retrieval",
                    "metric_name": f"{candidate}.d02_tfidf.{metric}",
                    "value": float(row.get(key, 0.0)),
                    "metric_type": "gate" if metric in {"aligned_runtime_span_hit_at_20", "route_accuracy"} else "diagnostic",
                    "gate_status": "not_configured",
                    "threshold": None,
                    "blocking_level": "warning"
                    if metric in {"aligned_runtime_span_hit_at_20", "route_accuracy"}
                    else "info",
                    "owner_layer": "retrieval",
                    "source_path": _relative(comparison_path),
                    "notes": "D02 fixed TF-IDF retrieval impact for selected router candidates.",
                }
            )
    return metrics


def _failure_slices(reports: dict[str, dict[str, Any]]) -> list[dict[str, Any]]:
    output: list[dict[str, Any]] = []
    for candidate, report in reports.items():
        for item in report.get("failure_slices", []) or []:
            output.append(
                {
                    "failure_tag": f"{candidate}.{item.get('failure_tag', '')}",
                    "count": item.get("count", 0),
                    "primary_failure_layer": "router",
                    "contributing_layers": ["router"],
                    "owner_layer": "router",
                    "fix_route": "router_profile_threshold_or_boundary_rule_update",
                    "source_path": item.get("source_path", ""),
                }
            )
    return output


def _write_selection_yaml(path: Path, payload: dict[str, Any]) -> None:
    _dump_yaml(path, payload)


def _write_aggregate_report(
    *,
    output_dir: Path,
    run_id: str,
    router_cases_path: Path,
    retrieval_cases_path: Path | None,
    base_runtime_config_path: Path,
    candidates: list[str],
    rows: list[dict[str, Any]],
    router_reports: dict[str, dict[str, Any]],
    selected: dict[str, Any],
    regression_rows: list[dict[str, Any]],
) -> dict[str, Any]:
    comparison_path = output_dir / "comparison.csv"
    selected_path = output_dir / "selected_router_candidate.yaml"
    report_path = output_dir / "report.json"
    manifest_path = output_dir / "manifest.json"

    for row in rows:
        row["selected"] = str(row["candidate"]) == str(selected["candidate"])
    _write_csv(comparison_path, rows)
    _write_selection_yaml(selected_path, selected)

    cases = load_jsonl(router_cases_path)
    manifest = {
        "schema_version": "eval_run_manifest_v1",
        "run_id": run_id,
        "created_at": _utc_now(),
        "result_type": "formal",
        "git_sha": _git_sha(),
        "track": TRACK,
        "domain_set_id": DOMAIN_SET_ID,
        "runtime_profile": "doc2dial_aligned_router_tuning_v1",
        "case_set_id": router_cases_path.stem,
        "case_source_path": _relative(router_cases_path),
        "retrieval_case_source_path": _relative(retrieval_cases_path) if retrieval_cases_path else "",
        "base_runtime_config_path": _relative(base_runtime_config_path),
        "split": "dev",
        "case_count": len(cases),
        "candidates": candidates,
        "selected_candidate": selected["candidate"],
        "default_runtime_changed": False,
        "output_paths": {
            "comparison": _relative(comparison_path),
            "selected_router_candidate": _relative(selected_path),
            "regression_cases": _relative(output_dir / "regression_cases.jsonl"),
            "report": _relative(report_path),
        },
        "notes": {
            "individual_router_reports_are_diagnostic": True,
            "d02_reports_are_diagnostic": True,
            "generation_used": False,
            "retriever_variant_changed": False,
            "regression_candidates_are_not_training_or_hidden": True,
        },
    }
    write_json(manifest_path, manifest)

    report = {
        "schema_version": "eval_report_v1",
        "report_id": f"{run_id}_report",
        "run_id": run_id,
        "created_at": _utc_now(),
        "result_type": "formal",
        "track": TRACK,
        "domain_set_id": DOMAIN_SET_ID,
        "runtime_profile": "doc2dial_aligned_router_tuning_v1",
        "domain_config_dir": "candidate_specific",
        "case_set_id": router_cases_path.stem,
        "case_source_path": _relative(router_cases_path),
        "prediction_path": "candidate_specific",
        "trace_path": "candidate_specific",
        "score_path": "candidate_specific",
        "details_path": "candidate_specific",
        "report_source_path": _relative(report_path),
        "dataset_composition": _dataset_composition(cases),
        "metrics": _aggregate_metric_rows(rows=rows, comparison_path=comparison_path),
        "failure_slices": _failure_slices(router_reports),
        "selected_router_candidate": selected,
        "regression_candidate_count": len(regression_rows),
        "claim_boundary": {
            "allowed_claims": [
                "O03 compared router profile/threshold candidates on the same D01 router dev set.",
                "Only selected candidates and baseline were checked on D02 fixed TF-IDF routed retrieval.",
                "No default runtime config, retriever variant, reranker, or generation path was changed.",
            ],
            "disallowed_claims": [
                "Generation quality improved.",
                "A hidden set was created.",
                "Regression candidates are training data.",
                "A candidate should replace the runtime default without a later final gate.",
            ],
        },
        "ingestion": {
            "ingestion_status": "ready_for_scorecard_ingestion",
            "scorecard_namespace": "aligned_main",
            "required_fields_present": True,
            "rejection_reasons": [],
        },
    }
    write_json(report_path, report)
    return report


def run_router_tuning(
    *,
    router_cases_path: Path,
    runtime_config_path: Path,
    output_dir: Path,
    run_id: str,
    candidates: list[str],
    validation_profile: str | None = "formal",
    retrieval_cases_path: Path | None = DEFAULT_RETRIEVAL_CASES,
    top_k: int = 20,
    d02_limit: int | None = None,
    regression_candidates_path: Path = DEFAULT_REGRESSION_CANDIDATES,
    failure_examples_path: Path = O01_FAILURE_EXAMPLES,
) -> dict[str, Any]:
    unknown = sorted(set(candidates) - set(CANDIDATE_DEFINITIONS))
    if unknown:
        raise ValueError(f"Unsupported router tuning candidates: {unknown}")
    if "baseline" not in candidates:
        candidates = ["baseline", *candidates]

    cases = load_jsonl(router_cases_path)
    validation_errors, _ = validate_router_cases(cases, profile=validation_profile)
    if validation_errors:
        raise ValueError("Input cases failed validation:\n" + "\n".join(validation_errors))

    output_dir.mkdir(parents=True, exist_ok=True)
    candidate_runtime_paths: dict[str, Path] = {}
    router_reports: dict[str, dict[str, Any]] = {}
    rows_by_candidate: dict[str, dict[str, Any]] = {}

    for candidate in candidates:
        runtime_path = prepare_candidate_config(
            candidate=candidate,
            base_runtime_config_path=runtime_config_path,
            output_dir=output_dir,
        )
        candidate_runtime_paths[candidate] = runtime_path
        candidate_run_id = f"{run_id}_{candidate}_d01"
        router_report = run_aligned_router_eval(
            cases_path=router_cases_path,
            output_dir=output_dir / candidate / "d01_router",
            runtime_config_path=runtime_path,
            result_type="diagnostic",
            run_id=candidate_run_id,
            validation_profile=validation_profile,
        )
        router_reports[candidate] = router_report
        details_path = output_dir / candidate / "d01_router" / "details.jsonl"
        rows_by_candidate[candidate] = _candidate_row(
            candidate=candidate,
            run_id=candidate_run_id,
            runtime_config_path=runtime_path,
            router_report=router_report,
            all_case_accuracy=_details_all_case_accuracy(details_path),
        )

    baseline = rows_by_candidate["baseline"]
    d01_eligible = [
        candidate
        for candidate, row in rows_by_candidate.items()
        if candidate == "baseline" or _passes_router_minimum(row, baseline)
    ]
    for candidate, row in rows_by_candidate.items():
        passed = candidate in d01_eligible
        row["d01_minimum_gate"] = "pass" if passed else "fail"
        if not passed:
            row["notes"] = "D01 minimum failed; D02 not run for this candidate."

    d02_candidates = d01_eligible if retrieval_cases_path is not None else []
    for candidate in d02_candidates:
        rows_by_candidate[candidate].update(
            _run_d02_for_candidate(
                candidate=candidate,
                run_id=run_id,
                retrieval_cases_path=retrieval_cases_path,
                runtime_config_path=candidate_runtime_paths[candidate],
                output_dir=output_dir,
                top_k=top_k,
                limit=d02_limit,
            )
        )

    baseline = rows_by_candidate["baseline"]
    for candidate, row in rows_by_candidate.items():
        if candidate not in d02_candidates:
            row["d02_minimum_gate"] = "not_run"
            row["selectable"] = False
            continue
        d02_passed = _passes_d02_minimum(row, baseline)
        row["d02_minimum_gate"] = "pass" if d02_passed else "fail"
        row["selectable"] = bool(candidate in d01_eligible and d02_passed)
        if not d02_passed:
            row["notes"] = "D02 minimum failed; candidate would reduce routed retrieval or route accuracy."

    selectable = [
        row
        for candidate, row in rows_by_candidate.items()
        if candidate != "baseline" and bool(row.get("selectable", False))
    ]
    selected_row = max(selectable, key=_selection_score) if selectable else rows_by_candidate["baseline"]
    selected_candidate = str(selected_row["candidate"])
    selected = {
        "schema_version": "selected_router_candidate_v1",
        "selected_at": _utc_now(),
        "stage_id": "O03_router_keyword_profile_threshold_tuning",
        "candidate": selected_candidate,
        "selected_router_input_variant": "current_runtime_input",
        "selected_router_backend": "keyword_tfidf",
        "selected_router_config_path": _relative(candidate_runtime_paths[selected_candidate]),
        "default_runtime_changed": False,
        "selection_reason": (
            "Best non-baseline candidate passed D01 and D02 minimum gates."
            if selected_candidate != "baseline"
            else "No non-baseline candidate passed both D01 router and D02 routed-retrieval minimum gates."
        ),
        "router_metrics": {
            metric: selected_row.get(metric, 0.0)
            for metric in ("router_all_case_accuracy", *ROUTER_METRICS)
        },
        "routed_retrieval_impact": {
            metric: selected_row.get(f"d02_{metric}", None) for metric in RETRIEVAL_METRICS
        },
        "baseline_router_metrics": {
            metric: baseline.get(metric, 0.0) for metric in ("router_all_case_accuracy", *ROUTER_METRICS)
        },
        "baseline_routed_retrieval": {
            metric: baseline.get(f"d02_{metric}", None) for metric in RETRIEVAL_METRICS
        },
        "acceptance": {
            "target_aligned_domain_accuracy": float(selected_row.get("aligned_domain_accuracy", 0.0)) >= 0.85,
            "target_aligned_cross_domain_misroute_rate": float(
                selected_row.get("aligned_cross_domain_misroute_rate", 1.0)
            )
            <= 0.12,
            "target_aligned_top2_recall": float(selected_row.get("aligned_top2_recall", 0.0)) >= 0.94,
            "minimum_router_gate": selected_row.get("d01_minimum_gate") == "pass",
            "minimum_d02_gate": selected_row.get("d02_minimum_gate") == "pass",
        },
    }

    regression_output_path = output_dir / "regression_cases.jsonl"
    regression_rows = _copy_regression_candidates(
        source_cases_path=router_cases_path,
        failure_examples_path=failure_examples_path,
        output_path=regression_output_path,
        data_eval_path=regression_candidates_path,
    )
    rows = [rows_by_candidate[candidate] for candidate in candidates]
    return _write_aggregate_report(
        output_dir=output_dir,
        run_id=run_id,
        router_cases_path=router_cases_path,
        retrieval_cases_path=retrieval_cases_path,
        base_runtime_config_path=runtime_config_path,
        candidates=candidates,
        rows=rows,
        router_reports=router_reports,
        selected=selected,
        regression_rows=regression_rows,
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="Run O03 router profile/threshold tuning.")
    parser.add_argument("--cases", default=str(DEFAULT_ROUTER_CASES))
    parser.add_argument("--runtime-config", default=str(DEFAULT_RUNTIME_CONFIG))
    parser.add_argument("--retrieval-cases", default=str(DEFAULT_RETRIEVAL_CASES))
    parser.add_argument("--output-dir", default=str(DEFAULT_OUTPUT_DIR))
    parser.add_argument("--run-id", default="router_tuning_v1")
    parser.add_argument("--candidates", nargs="+", default=list(CANDIDATE_DEFINITIONS), choices=list(CANDIDATE_DEFINITIONS))
    parser.add_argument("--validation-profile", choices=["smoke", "formal", "none"], default="formal")
    parser.add_argument("--top-k", type=int, default=20)
    parser.add_argument("--d02-limit", type=int, default=0)
    parser.add_argument("--regression-candidates-out", default=str(DEFAULT_REGRESSION_CANDIDATES))
    parser.add_argument("--failure-examples", default=str(O01_FAILURE_EXAMPLES))
    args = parser.parse_args()

    retrieval_cases_path = repo_path(args.retrieval_cases) if args.retrieval_cases else None
    validation_profile = None if args.validation_profile == "none" else args.validation_profile
    report = run_router_tuning(
        router_cases_path=repo_path(args.cases),
        runtime_config_path=repo_path(args.runtime_config),
        output_dir=repo_path(args.output_dir),
        run_id=args.run_id,
        candidates=list(args.candidates),
        validation_profile=validation_profile,
        retrieval_cases_path=retrieval_cases_path,
        top_k=args.top_k,
        d02_limit=args.d02_limit or None,
        regression_candidates_path=repo_path(args.regression_candidates_out),
        failure_examples_path=repo_path(args.failure_examples),
    )
    selected = report["selected_router_candidate"]
    print(
        json.dumps(
            {
                "report": report["report_source_path"],
                "selected_candidate": selected["candidate"],
                "selection_reason": selected["selection_reason"],
                "router_metrics": selected["router_metrics"],
                "routed_retrieval_impact": selected["routed_retrieval_impact"],
            },
            ensure_ascii=False,
            indent=2,
            sort_keys=True,
        )
    )


if __name__ == "__main__":
    main()
