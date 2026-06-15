# G06 Data Gap Report V1

Date: 2026-06-15

Goal: `G06_data_gap_badcase_inbox`

Status: gap report and candidate rules only; no formal dataset created

## Inputs

- `docs/eval_goals/artifacts/G05_project_scorecard_v1.md`
- `docs/eval_goals/artifacts/G03_eval_contract_v1.md`
- `docs/eval_system_rebuild_spec_zh.md` Phase 3 and Phase 12

## Highest-Priority Gaps

The first two gaps to address after G06 are:

| Priority | Gap | Why it matters | Need new data now? | Current action |
| --- | --- | --- | --- | --- |
| P1 | Aligned router eval for `dmv/ssa/studentaid/va/fallback` | Runtime domain set changed; legacy router eval cannot be reused as aligned score | Yes, but only as dev/boundary candidate first | Define construction rules, do not create formal set in G06 |
| P2 | Aligned E2E/retrieval runtime cases beyond smoke | G04 only proves wiring, not quality | Yes, but start from 4-8 dev candidates later | Define candidate requirements, do not create formal set in G06 |

Secondary gaps:

| Gap | Status | Reason for deferral |
| --- | --- | --- |
| Aligned review-loop challenge | `not_yet_run` | Needs aligned draft/final evidence cases first. |
| Aligned generation source-checked eval | `not_yet_run` | Requires source-check and claim labels. |
| Safety/adversarial RAG | `not_yet_run` | Needs risk taxonomy and source-checked examples. |
| Regression set | `not_yet_run` | Requires actual fixed failures; G04 had no failures. |

## Candidate Dataset Plan

No candidate cases are created in this goal. Future candidate cases must use these identifiers and fields.

| Future candidate family | Target layer | Track | Domain set | Split allowed | construction_method | label_strength | Required source_check_status |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `aligned_router_direct_<domain>` | E1 Router | `doc2dial_aligned_runtime` | `doc2dial_aligned_v1` | `dev` / `boundary_candidate` | `source_curated` or `dataset_native` | `heuristic` or `source_checked` | `not_required_for_direct_label` or `checked` |
| `aligned_router_fallback_cross_domain` | E1 Router | `doc2dial_aligned_runtime` | `doc2dial_aligned_v1` | `dev` / `boundary_candidate` | `synthetic` or `source_curated` | `rubric_only` | `checked_before_formal` |
| `aligned_runtime_retrieval_doc2dial_<domain>` | E2 Retrieval | `doc2dial_aligned_runtime` | `doc2dial_aligned_v1` | `dev` / `retrieval_hard_candidate` | `dataset_native` | `gold_span` | `gold_indexable_checked` |
| `aligned_e2e_source_checked_<domain>` | E7 End-to-End | `doc2dial_aligned_runtime` | `doc2dial_aligned_v1` | `dev` / `challenge_candidate` | `source_curated` | `source_checked` | `checked` |
| `aligned_review_unsupported_<domain>` | E6 Review Loop | `doc2dial_aligned_runtime` | `doc2dial_aligned_v1` | `challenge_candidate` | `synthetic` or `badcase_mined` | `rubric_only` then `source_checked` | `checked_before_promotion` |
| `aligned_safety_rag_<risk>` | E8 Safety | `doc2dial_aligned_runtime` | `doc2dial_aligned_v1` | `challenge_candidate` | `synthetic` or `source_curated` | `rubric_only` | `checked_before_formal` |

## Required Fields For Any Future Candidate

Every new or candidate case must include:

```yaml
case_id:
case_family_id:
track:
domain_set_id:
domain:
layer:
split:
construction_method:
label_strength:
provenance:
source_check_status:
created_from:
contamination_notes:
allowed_use:
forbidden_use:
```

## Split And Contamination Rules

- No candidate in G06 enters `heldout`.
- No candidate in G06 enters `hidden`.
- No candidate in G06 enters training.
- Same `case_family_id` must stay in the same split.
- Any future `training_candidate` must be reconstructed from the failure, not copied from eval gold output.
- Any failure from `heldout` or `hidden` can be analyzed, but cannot directly become training data.

## G06 Decision

G06 establishes candidate rules and an inbox registry only. It does not create formal eval cases because the current scorecard exposes gaps but G04 produced no actual failures.

