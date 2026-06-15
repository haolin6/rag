from __future__ import annotations

import argparse
import csv
import json
from collections import Counter, defaultdict
from dataclasses import dataclass
from pathlib import Path
from typing import Any


DOMAINS = ("dmv", "ssa", "studentaid", "va")


@dataclass(frozen=True)
class RouterFailureSummary:
    run_id: str
    total_cases: int
    failure_cases: int
    runtime_total_cases: int
    runtime_router_failures: int
    output_dir: Path


def _read_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def _read_jsonl(path: Path) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            rows.append(json.loads(line))
    return rows


def _write_csv(path: Path, rows: list[dict[str, Any]], fieldnames: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        for row in rows:
            writer.writerow({key: row.get(key, "") for key in fieldnames})


def _write_jsonl(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as handle:
        for row in rows:
            handle.write(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n")


def _route_mode(row: dict[str, Any]) -> str:
    if row.get("should_abstain") or not row.get("expected_domain"):
        return "fallback_or_clarify_expected"
    return "single_domain_expected"


def _fallback_error_type(row: dict[str, Any]) -> str:
    if bool(row.get("domain_ok")):
        return ""
    expected_domain = str(row.get("expected_domain") or "")
    predicted_domain = str(row.get("predicted_domain") or "")
    should_abstain = bool(row.get("should_abstain")) or not expected_domain
    if should_abstain and predicted_domain:
        return "missed_fallback_or_clarify"
    if not should_abstain and not predicted_domain:
        return "false_fallback_or_low_confidence_abstain"
    if not should_abstain and predicted_domain != expected_domain:
        return "wrong_single_domain"
    return "other_route_failure"


def _top2_contains_gold(row: dict[str, Any]) -> bool:
    expected_domain = str(row.get("expected_domain") or "")
    if not expected_domain:
        return False
    return expected_domain in [str(item) for item in row.get("predicted_top2_domains", [])]


def _failure_tag(row: dict[str, Any]) -> str:
    if bool(row.get("domain_ok")):
        return ""
    fallback_error_type = _fallback_error_type(row)
    category = str(row.get("case_category") or "unknown")
    if fallback_error_type == "missed_fallback_or_clarify":
        subclass = str(row.get("boundary_subclass") or "boundary")
        return f"boundary_missed_fallback.{subclass}"
    if fallback_error_type == "false_fallback_or_low_confidence_abstain":
        return f"{category}.false_fallback_or_low_confidence_abstain"
    if _top2_contains_gold(row):
        return f"{category}.gold_in_top2_but_not_top1_or_abstained"
    return f"{category}.gold_missing_from_top2_profile_or_keyword_gap"


def _slice_rows(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    slice_values: dict[str, list[str]] = {
        "case_category": [],
        "construction_method": [],
        "route_mode": [],
        "fallback_error_type": [],
        "top2_contains_gold": [],
        "boundary_subclass": [],
        "failure_tag": [],
    }
    grouped: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)
    for row in rows:
        values = {
            "case_category": str(row.get("case_category") or "unknown"),
            "construction_method": str(row.get("construction_method") or "unknown"),
            "route_mode": _route_mode(row),
            "fallback_error_type": _fallback_error_type(row) or "none",
            "top2_contains_gold": str(_top2_contains_gold(row)).lower(),
            "boundary_subclass": str(row.get("boundary_subclass") or "none"),
            "failure_tag": _failure_tag(row) or "none",
        }
        for slice_type in slice_values:
            grouped[(slice_type, values[slice_type])].append(row)

    output: list[dict[str, Any]] = []
    for (slice_type, slice_key), members in sorted(grouped.items()):
        failures = [row for row in members if not bool(row.get("domain_ok"))]
        top2_count = sum(1 for row in failures if _top2_contains_gold(row))
        output.append(
            {
                "slice_type": slice_type,
                "slice_key": slice_key,
                "case_count": len(members),
                "failure_count": len(failures),
                "failure_rate": round(len(failures) / len(members), 6) if members else 0.0,
                "top2_contains_gold_failure_count": top2_count,
                "top2_contains_gold_failure_rate": round(top2_count / len(failures), 6)
                if failures
                else 0.0,
            }
        )
    return output


def _confusion_rows(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    grouped: Counter[tuple[str, str]] = Counter()
    failed: Counter[tuple[str, str]] = Counter()
    for row in rows:
        gold = str(row.get("expected_domain") or "fallback")
        pred = str(row.get("predicted_domain") or "fallback")
        key = (gold, pred)
        grouped[key] += 1
        if not bool(row.get("domain_ok")):
            failed[key] += 1

    output: list[dict[str, Any]] = []
    for (gold, pred), count in sorted(grouped.items()):
        output.append(
            {
                "gold_domain": gold,
                "predicted_domain": pred,
                "case_count": count,
                "failure_count": failed[(gold, pred)],
                "failure_rate": round(failed[(gold, pred)] / count, 6) if count else 0.0,
            }
        )
    return output


def _failure_examples(rows: list[dict[str, Any]], *, per_tag_limit: int = 5) -> list[dict[str, Any]]:
    counts: Counter[str] = Counter()
    examples: list[dict[str, Any]] = []
    for row in rows:
        if bool(row.get("domain_ok")):
            continue
        tag = _failure_tag(row)
        if counts[tag] >= per_tag_limit:
            continue
        counts[tag] += 1
        examples.append(
            {
                "case_id": row.get("case_id") or row.get("id"),
                "case_category": row.get("case_category", ""),
                "boundary_subclass": row.get("boundary_subclass", ""),
                "construction_method": row.get("construction_method", ""),
                "expected_domain": row.get("expected_domain") or "fallback",
                "predicted_domain": row.get("predicted_domain") or "fallback",
                "predicted_top2_domains": row.get("predicted_top2_domains", []),
                "predicted_confidence": row.get("predicted_confidence", ""),
                "top2_contains_gold": _top2_contains_gold(row),
                "fallback_error_type": _fallback_error_type(row),
                "failure_tag": tag,
                "reason": row.get("reason", ""),
            }
        )
    return examples


def _runtime_overlap_rows(runtime_rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    total = len(runtime_rows)
    router_failures = [
        row for row in runtime_rows if row.get("primary_failure_layer") == "router"
    ]
    output: list[dict[str, Any]] = [
        {
            "slice_type": "overall",
            "slice_key": "total_runtime_cases",
            "case_count": total,
            "router_failure_count": len(router_failures),
            "router_failure_rate": round(len(router_failures) / total, 6) if total else 0.0,
        }
    ]
    total_by_gold: Counter[str] = Counter(str(row.get("gold_domain") or "unknown") for row in runtime_rows)
    by_gold: Counter[str] = Counter(str(row.get("gold_domain") or "unknown") for row in router_failures)
    for domain, count in sorted(by_gold.items()):
        domain_total = total_by_gold[domain]
        output.append(
            {
                "slice_type": "gold_domain",
                "slice_key": domain,
                "case_count": domain_total,
                "router_failure_count": count,
                "router_failure_rate": round(count / domain_total, 6) if domain_total else 0.0,
            }
        )
    by_pair: Counter[tuple[str, str]] = Counter(
        (
            str(row.get("gold_domain") or "unknown"),
            str(row.get("predicted_domain") or "fallback"),
        )
        for row in router_failures
    )
    for (gold, pred), count in sorted(by_pair.items()):
        gold_total = total_by_gold[gold]
        output.append(
            {
                "slice_type": "gold_to_predicted_domain",
                "slice_key": f"{gold}->{pred}",
                "case_count": gold_total,
                "router_failure_count": count,
                "router_failure_rate": round(count / gold_total, 6) if gold_total else 0.0,
            }
        )
    return output


def _report_metric(report: dict[str, Any], name: str) -> Any:
    for row in report.get("metrics", []):
        if row.get("metric_name") == name:
            return row.get("value")
    return ""


def _write_markdown_report(
    path: Path,
    *,
    run_id: str,
    details_rows: list[dict[str, Any]],
    runtime_rows: list[dict[str, Any]],
    report: dict[str, Any],
    slice_rows: list[dict[str, Any]],
) -> None:
    failures = [row for row in details_rows if not bool(row.get("domain_ok"))]
    failure_by_category = Counter(str(row.get("case_category") or "unknown") for row in failures)
    failure_by_tag = Counter(_failure_tag(row) for row in failures)
    top2_failures = sum(1 for row in failures if _top2_contains_gold(row))
    runtime_router_failures = sum(
        1 for row in runtime_rows if row.get("primary_failure_layer") == "router"
    )
    total = len(details_rows)
    failure_count = len(failures)
    top_tags = failure_by_tag.most_common(8)
    category_rows = "\n".join(
        f"| `{key}` | {value} |" for key, value in sorted(failure_by_category.items())
    )
    tag_rows = "\n".join(f"| `{key}` | {value} |" for key, value in top_tags)
    top2_rate = top2_failures / failure_count if failure_count else 0.0
    runtime_rate = runtime_router_failures / len(runtime_rows) if runtime_rows else 0.0

    next_hypothesis = (
        "O02 should still test history-aware router inputs, but O03 must also tune "
        "keyword/profile/boundary behavior because direct and boundary failures are at least as prominent as context failures."
    )
    if failure_by_category.get("context_dependent_domain", 0) > max(
        failure_by_category.get("direct_single_domain", 0),
        failure_by_category.get("boundary_or_fallback", 0),
    ):
        next_hypothesis = (
            "O02 history-aware router input is the primary next step because context-dependent failures dominate."
        )

    content = f"""# O01 Router Failure Analysis Report

```yaml
run_id: {run_id}
stage_id: O01_router_failure_analysis
source_details: reports/experiments/aligned_router_eval_v1/formal/details.jsonl
runtime_failure_source: reports/experiments/aligned_runtime_retrieval_ablation_v1/tfidf/failure_attribution.jsonl
```

## Baseline Metrics

| Metric | Value |
| --- | ---: |
| aligned_domain_accuracy | `{_report_metric(report, "aligned_domain_accuracy")}` |
| aligned_top2_recall | `{_report_metric(report, "aligned_top2_recall")}` |
| aligned_cross_domain_misroute_rate | `{_report_metric(report, "aligned_cross_domain_misroute_rate")}` |
| aligned_context_domain_accuracy | `{_report_metric(report, "aligned_context_domain_accuracy")}` |
| aligned_boundary_fallback_accuracy | `{_report_metric(report, "aligned_boundary_fallback_accuracy")}` |

## Count Alignment

| Item | Count |
| --- | ---: |
| D01 router cases | {total} |
| D01 router failures | {failure_count} |
| D01 failures with gold in top2 | {top2_failures} |
| D01 top2-containing failure rate | `{top2_rate:.6f}` |
| D02 runtime cases | {len(runtime_rows)} |
| D02 primary router failures | {runtime_router_failures} |
| D02 primary router failure rate | `{runtime_rate:.6f}` |

## Failure By Case Category

| Case category | Failure count |
| --- | ---: |
{category_rows}

## Top Failure Tags

| Failure tag | Count |
| --- | ---: |
{tag_rows}

## Interpretation

- D01 has {failure_count} router failures out of {total} cases.
- {top2_failures} of those failures still include the gold domain in top2, so a non-trivial subset is ranking/threshold related rather than pure profile coverage.
- D02 has {runtime_router_failures} primary router failures out of {len(runtime_rows)} runtime retrieval cases, confirming that routed retrieval loss is not only a retriever issue.
- {next_hypothesis}

## Next Step

Proceed to O02 router input resolution ablation, but keep O03 keyword/profile/threshold tuning on the critical path. If O02 history-aware variants do not pass their gates, keep the current router input and use this report to drive O03 targeted rules.
"""
    path.write_text(content, encoding="utf-8")


def build_router_failure_analysis(
    *,
    details_path: Path,
    runtime_failure_path: Path,
    router_report_path: Path,
    output_dir: Path,
    run_id: str = "router_failure_analysis_v1",
) -> RouterFailureSummary:
    details_rows = _read_jsonl(details_path)
    runtime_rows = _read_jsonl(runtime_failure_path)
    report = _read_json(router_report_path)
    output_dir.mkdir(parents=True, exist_ok=True)

    confusion = _confusion_rows(details_rows)
    slices = _slice_rows(details_rows)
    examples = _failure_examples(details_rows)
    runtime_overlap = _runtime_overlap_rows(runtime_rows)

    _write_csv(
        output_dir / "router_confusion_matrix.csv",
        confusion,
        ["gold_domain", "predicted_domain", "case_count", "failure_count", "failure_rate"],
    )
    _write_csv(
        output_dir / "router_failure_slices.csv",
        slices,
        [
            "slice_type",
            "slice_key",
            "case_count",
            "failure_count",
            "failure_rate",
            "top2_contains_gold_failure_count",
            "top2_contains_gold_failure_rate",
        ],
    )
    _write_jsonl(output_dir / "router_failure_examples.jsonl", examples)
    _write_csv(
        output_dir / "runtime_router_failure_overlap.csv",
        runtime_overlap,
        [
            "slice_type",
            "slice_key",
            "case_count",
            "router_failure_count",
            "router_failure_rate",
        ],
    )
    _write_markdown_report(
        output_dir / "report.md",
        run_id=run_id,
        details_rows=details_rows,
        runtime_rows=runtime_rows,
        report=report,
        slice_rows=slices,
    )
    return RouterFailureSummary(
        run_id=run_id,
        total_cases=len(details_rows),
        failure_cases=sum(1 for row in details_rows if not bool(row.get("domain_ok"))),
        runtime_total_cases=len(runtime_rows),
        runtime_router_failures=sum(
            1 for row in runtime_rows if row.get("primary_failure_layer") == "router"
        ),
        output_dir=output_dir,
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="Build O01 router failure analysis artifacts.")
    parser.add_argument(
        "--details",
        type=Path,
        default=Path("reports/experiments/aligned_router_eval_v1/formal/details.jsonl"),
    )
    parser.add_argument(
        "--runtime-failures",
        type=Path,
        default=Path(
            "reports/experiments/aligned_runtime_retrieval_ablation_v1/tfidf/failure_attribution.jsonl"
        ),
    )
    parser.add_argument(
        "--router-report",
        type=Path,
        default=Path("reports/experiments/aligned_router_eval_v1/formal/report.json"),
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path("reports/experiments/optimization/router_failure_analysis_v1"),
    )
    parser.add_argument("--run-id", default="router_failure_analysis_v1")
    args = parser.parse_args()

    summary = build_router_failure_analysis(
        details_path=args.details,
        runtime_failure_path=args.runtime_failures,
        router_report_path=args.router_report,
        output_dir=args.output_dir,
        run_id=args.run_id,
    )
    print(
        json.dumps(
            {
                "run_id": summary.run_id,
                "total_cases": summary.total_cases,
                "failure_cases": summary.failure_cases,
                "runtime_total_cases": summary.runtime_total_cases,
                "runtime_router_failures": summary.runtime_router_failures,
                "output_dir": str(summary.output_dir),
            },
            ensure_ascii=False,
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
