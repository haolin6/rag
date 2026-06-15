# G04 Thin Slice Report V1

Date: 2026-06-15

Goal: `G04_thin_vertical_slice`

Result type: `smoke_only`

## Command

The smoke used a compact read-only Python runner that loaded `configs/runtime/doc2dial_aligned.yaml` once and executed four in-memory chat calls. It did not write to `data/eval` or `reports`.

Important environment adjustment:

```powershell
$env:PYTHONIOENCODING='utf-8'
```

This was required because Windows GBK output failed to print one citation character in the first attempt. The retry used the same read-only runtime path and succeeded.

## Runtime Manifest

```yaml
run_id: g04_aligned_thin_slice_smoke_2026_06_15
track: doc2dial_aligned_runtime
domain_set_id: doc2dial_aligned_v1
runtime_profile: configs/runtime/doc2dial_aligned.yaml
domain_config_dir: configs/domains_doc2dial_runtime
embedding_backend: tfidf
response_mode: template
rerank_backend: none
case_count: 4
domains:
  - dmv
  - ssa
  - studentaid
  - va
result_type: smoke_only
```

## Prediction Summary

| Case id | Expected | Predicted | Confidence | Top2 | Tool | Citations | Top citation | Smoke pass |
| --- | --- | --- | ---: | --- | --- | ---: | --- | --- |
| `g04_dmv_address_change` | `dmv` | `dmv` | 0.9340 | `dmv, va` | `retrieve_knowledge` | 20 | `doc2dial_dmv_information-about-transaction-entries-3-0_section_small_0009` | true |
| `g04_ssa_card` | `ssa` | `ssa` | 0.9098 | `ssa, va` | `retrieve_knowledge` | 20 | `doc2dial_ssa_learn-what-documents-you-will-need-to-get-a-social-security-card-social-security-administration-17-0_section_small_0002` | true |
| `g04_studentaid_fafsa` | `studentaid` | `studentaid` | 0.9283 | `studentaid, dmv` | `retrieve_knowledge` | 20 | `doc2dial_studentaid_fafsa-help-federal-student-aid-1-0_section_small_0002` | true |
| `g04_va_disability` | `va` | `va` | 0.9269 | `va, ssa` | `retrieve_knowledge` | 20 | `doc2dial_va_va-disability-compensation-veterans-affairs-1-0_section_small_0002` | true |

## Trace Coverage

All four cases included these trace stages:

```text
router_handoff
tool_plan
query_rewrite
prepare_retrieval
retrieve
```

This satisfies G04's minimum traceability requirement for:

- E1 Router
- E2 Retrieval
- E4 Generation
- E7 End-to-End

## Scores

These are smoke diagnostics, not formal quality metrics.

| Metric | Type | Value | Owner layer | Gate status | Boundary |
| --- | --- | ---: | --- | --- | --- |
| `route_smoke_pass_rate` | diagnostic | 4/4 | router | pass | Confirms label space and profile routing only. |
| `retrieval_smoke_citation_present_rate` | diagnostic | 4/4 | retrieval | pass | Confirms retrieval returned citations, not strict gold span hit. |
| `generation_smoke_response_present_rate` | diagnostic | 4/4 | generation | pass | Confirms template output exists, not answer quality. |
| `trace_completeness_smoke_rate` | diagnostic | 4/4 | e2e | pass | Confirms required trace stages exist. |

## Failure Slice

No smoke failures were observed.

If any of these had failed, the badcase route would have been:

| Failure | Owner layer | Candidate route |
| --- | --- | --- |
| wrong domain | router | router boundary candidate |
| no citations / no retrieval | retrieval | retrieval hard candidate |
| response missing despite evidence | generation | generation repair candidate |
| missing trace stage | e2e/orchestration | trace instrumentation candidate |

## Claim Boundary

Allowed claim:

- The aligned runtime profile can run a thin route/retrieve/generate path for four Doc2Dial-aligned domains.
- The G03 contract can represent case, prediction, trace, score, and report for this thin slice.

Disallowed claim:

- This is not a formal aligned benchmark.
- This does not prove answer correctness.
- This does not prove strict Doc2Dial span hit.
- This does not prove review-loop quality.
- This does not create a heldout, hidden, or regression set.

