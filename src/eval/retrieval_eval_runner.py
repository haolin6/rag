from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Any


def load_jsonl(path: Path) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    with path.open("r", encoding="utf-8") as handle:
        for line in handle:
            cleaned = line.strip()
            if cleaned:
                rows.append(json.loads(cleaned))
    return rows


def _hit_text(hit: dict[str, Any]) -> str:
    return " ".join(
        str(hit.get(field, "") or "") for field in ("chunk_id", "title", "source", "content")
    ).lower()


def _first_matching_rank(source: str, hits: list[dict[str, Any]]) -> int | None:
    needle = source.lower()
    for index, hit in enumerate(hits, start=1):
        if needle in _hit_text(hit):
            return index
    return None


def _is_evaluable(case: dict[str, Any]) -> bool:
    if str(case.get("expected_domain", "") or "") == "fallback":
        return False
    if bool(case.get("expected_need_clarification", False)):
        return False
    return bool(case.get("expected_source_substrings", []) or [])


def compute_metrics(
    cases: list[dict[str, Any]],
    predictions: list[dict[str, Any]],
    *,
    top_k: int = 3,
) -> tuple[list[dict[str, Any]], dict[str, float]]:
    prediction_index = {str(row["id"]): row for row in predictions}
    details: list[dict[str, Any]] = []
    evaluated = 0
    any_at_1 = 0
    any_at_k = 0
    all_at_k = 0
    reciprocal_rank_total = 0.0

    for case in cases:
        case_id = str(case["id"])
        prediction = prediction_index.get(case_id, {})
        expected_sources = list(case.get("expected_source_substrings", []) or [])
        top_hits = list(prediction.get("top_hits", []) or [])[:top_k]
        ranks = [
            _first_matching_rank(source, top_hits)
            for source in expected_sources
        ]
        matched_ranks = [rank for rank in ranks if rank is not None]
        evaluable = _is_evaluable(case)

        if evaluable:
            evaluated += 1
            if any(rank == 1 for rank in matched_ranks):
                any_at_1 += 1
            if matched_ranks:
                any_at_k += 1
                reciprocal_rank_total += 1.0 / min(matched_ranks)
            if len(matched_ranks) == len(expected_sources):
                all_at_k += 1

        details.append(
            {
                "id": case_id,
                "evaluated": evaluable,
                "expected_domain": case.get("expected_domain", ""),
                "retrieval_domain": prediction.get("retrieval_domain", ""),
                "expected_source_count": len(expected_sources),
                "matched_source_count": len(matched_ranks),
                "first_relevant_rank": min(matched_ranks) if matched_ranks else "",
                "any_source_at_1": any(rank == 1 for rank in matched_ranks),
                "any_source_at_k": bool(matched_ranks),
                "all_sources_at_k": len(matched_ranks) == len(expected_sources) if evaluable else False,
                "top_hit_chunk_id": top_hits[0].get("chunk_id", "") if top_hits else "",
                "top_hit_source": top_hits[0].get("source", "") if top_hits else "",
            }
        )

    denominator = evaluated if evaluated else 1
    metrics = {
        "case_count": float(len(cases)),
        "evaluated_case_count": float(evaluated),
        "skipped_case_count": float(len(cases) - evaluated),
        "source_any_hit_at_1": any_at_1 / denominator,
        "source_any_hit_at_k": any_at_k / denominator,
        "source_all_hit_at_k": all_at_k / denominator,
        "mean_reciprocal_rank": reciprocal_rank_total / denominator,
    }
    return details, metrics


def write_metrics_csv(path: Path, metrics: dict[str, float]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(["metric", "value"])
        for key, value in metrics.items():
            writer.writerow([key, f"{value:.4f}"])


def write_details_jsonl(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as handle:
        for row in rows:
            handle.write(json.dumps(row, ensure_ascii=False) + "\n")
