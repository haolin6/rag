# G06 Badcase Inbox Registry V1

Date: 2026-06-15

Goal: `G06_data_gap_badcase_inbox`

Status: initialized, empty

## Track-Separated Inboxes

| Inbox | Track | domain_set_id | Current entries | Allowed input |
| --- | --- | --- | ---: | --- |
| `doc2dial_aligned_runtime_badcase_inbox` | `doc2dial_aligned_runtime` | `doc2dial_aligned_v1` | 0 | Failures from aligned runtime runs only |
| `legacy_curated_runtime_badcase_inbox` | `legacy_curated_runtime` | `legacy_curated_v1` | 0 | Failures from legacy demo runs only |
| `studentaid_single_domain_generation_badcase_inbox` | `studentaid_single_domain_generation` | `studentaid_generation_v1` | 0 | Failures from studentaid generation/preference eval only |
| `doc2dial_gold_retrieval_offline_badcase_inbox` | `doc2dial_gold_retrieval_offline` | `doc2dial_aligned_v1` | 0 | Failures from offline Doc2Dial retrieval/rerank only |

## Entry Schema

Each future entry must include:

```yaml
badcase_id:
source_run_id:
source_case_id:
case_family_id:
track:
domain_set_id:
domain:
layer:
split:
construction_method: badcase_mined
label_strength:
provenance:
source_check_status:
created_from:
contamination_notes:
allowed_use:
forbidden_use:
raw_trace_ref:
prediction_ref:
score_ref:
failure_tags:
owner_layer:
owner_module:
promotion_status: inbox
promotion_target: none
```

## Current Entries

No entries.

Reason:

- G04 thin slice passed all smoke checks.
- G06 did not run new formal eval.
- No raw failure trace exists that should be copied into inbox.

## Admission Rule

An entry can be added only if:

- It has a raw trace or an explicit missing-trace failure.
- It has `track` and `domain_set_id`.
- It has `case_family_id` or an explicit reason why it cannot be assigned.
- It has `allowed_use` and `forbidden_use`.
- It is not copied from hidden or heldout into training.

