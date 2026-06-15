# G04 Mini Scorecard V1

Date: 2026-06-15

Goal: `G04_thin_vertical_slice`

Result type: `smoke_only`

## Scorecard Identity

```yaml
scorecard_id: g04_mini_scorecard_v1
run_id: g04_aligned_thin_slice_smoke_2026_06_15
track: doc2dial_aligned_runtime
domain_set_id: doc2dial_aligned_v1
runtime_profile: configs/runtime/doc2dial_aligned.yaml
domain_config_dir: configs/domains_doc2dial_runtime
corpus_snapshot_id: doc2dial_gold_chunks_section_small_v1
result_type: smoke_only
case_count: 4
```

## Dataset Composition

| Dimension | Value |
| --- | --- |
| Domains | `dmv`, `ssa`, `studentaid`, `va` |
| Split | `smoke` |
| Construction method | `source_curated` manual smoke queries |
| Label strength | `heuristic_label` |
| Eval layers | E1 Router, E2 Retrieval, E4 Generation, E7 End-to-End |
| Formal dataset? | No |
| Enters main scorecard? | No, not until G05 decides formal/diagnostic namespace |

## Layer Results

| Layer | Metric | Metric type | Value | Gate status | Owner layer | Fix route on failure |
| --- | --- | --- | ---: | --- | --- | --- |
| E1 Router | `route_smoke_pass_rate` | diagnostic | 4/4 | pass | router | router boundary candidate |
| E2 Retrieval | `retrieval_smoke_citation_present_rate` | diagnostic | 4/4 | pass | retrieval | retrieval hard candidate |
| E4 Generation | `generation_smoke_response_present_rate` | diagnostic | 4/4 | pass | generation | generation repair candidate |
| E7 End-to-End | `trace_completeness_smoke_rate` | diagnostic | 4/4 | pass | e2e/orchestration | trace instrumentation candidate |

## Gate Summary

```yaml
overall_gate_status: pass
blocking_failures: 0
warnings: 0
formal_quality_score: not_applicable
```

This pass only means the thin slice is wired. It does not mean the aligned RAG chain is high quality.

## Source Artifacts

- Case map: `docs/eval_goals/artifacts/G04_thin_slice_case_map_v1.md`
- Report: `docs/eval_goals/artifacts/G04_thin_slice_report_v1.md`
- Contract: `docs/eval_goals/artifacts/G03_eval_contract_v1.md`
- Runtime smoke: `docs/eval_goals/artifacts/G02_runtime_alignment_smoke.md`

## Next Use

G05 can use this mini scorecard as an input to the unified report/scorecard design. G05 must keep this result as `smoke_only` and separate it from formal aligned scorecard metrics.

