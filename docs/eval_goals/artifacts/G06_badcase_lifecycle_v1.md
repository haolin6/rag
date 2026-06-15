# G06 Badcase Lifecycle V1

Date: 2026-06-15

Goal: `G06_data_gap_badcase_inbox`

## Lifecycle

```text
raw_failure
-> badcase_inbox
-> deduplicated
-> triaged
-> source_checked
-> promotion_review
-> boundary_candidate | retrieval_hard_candidate | challenge_candidate | regression_candidate | training_candidate
```

## Required Badcase Fields

```yaml
badcase_id:
source_run_id:
source_case_id:
case_family_id:
track:
domain_set_id:
domain:
layer:
raw_trace_ref:
prediction_ref:
score_ref:
failure_tags:
owner_layer:
owner_module:
symptom:
root_cause:
source_check_status:
label_check_status:
duplicate_check_status:
contamination_check_status:
allowed_use:
forbidden_use:
promotion_status:
promotion_target:
promotion_reason:
created_at:
notes:
```

## Pool Definitions

| Pool | Purpose | Entry condition | Promotion allowed? |
| --- | --- | --- | --- |
| `badcase_inbox` | Raw failure storage | Failed run with trace or explicit missing trace | No |
| `triaged_badcases` | Failure has owner and tags | Inbox item reviewed | No |
| `boundary_candidates` | Boundary/clarification behavior | Source/rubric checked | Yes, after QA |
| `retrieval_hard_cases` | Retrieval misses or low rank | Gold evidence indexable | Yes, after indexability check |
| `generation_repair_candidates` | Candidate for generation repair | Evidence sufficient but answer wrong | Not training until reconstructed |
| `preference_candidates` | Candidate for DPO pair | Better/worse answer pair source-checked | Not DPO until pair QA |
| `regression_candidate` | Future regression | Fix exists and passes repeated verification | Yes, after repeated pass |
| `training_candidate` | Future training construction | Not from heldout/hidden, reconstructed | Yes, only after rebuild |

## Promotion Rules

| Target | Required condition | Forbidden shortcut |
| --- | --- | --- |
| `regression_candidate` | The bug is fixed and has passed repeated reruns | Do not add unfixed failures. |
| `boundary_candidate` | Source or rubric checked | Do not use synthetic unverified as formal boundary. |
| `retrieval_hard_candidate` | Gold evidence is indexable in current corpus/index | Do not use non-indexable gold as retrieval failure. |
| `training_candidate` | Does not come from heldout/hidden and is reconstructed | Do not copy eval gold output into training. |
| `challenge_candidate` | Risk/edge behavior is clear | Do not optimize repeatedly until it becomes benchmark overfit. |

## Track Separation

Badcase pools are separated by track:

```text
badcases/doc2dial_aligned_runtime/*
badcases/legacy_curated_runtime/*
badcases/studentaid_single_domain_generation/*
badcases/doc2dial_gold_retrieval_offline/*
```

Cross-track merging is forbidden. A legacy `irs/medicare` failure cannot be auto-merged into an aligned `dmv/va` badcase pool.

## Hidden/Heldout Policy

- `hidden` failures may be counted and inspected only through restricted review.
- `hidden` failures must not be copied into training, dev, regression, or boundary sets.
- `heldout` failures may become issue descriptions, but not direct training rows.
- If a training candidate is inspired by a heldout failure, it must be reconstructed from source documents and assigned a new `case_family_id` only if it is not semantically the same eval case.

## Current G06 State

No raw failures were promoted during G06.

Reason:

- G04 smoke passed all four cases.
- G06 did not run formal aligned eval.
- Creating synthetic failures would pollute the badcase loop.

