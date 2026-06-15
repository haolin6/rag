# G06 Badcase Triage Rubric V1

Date: 2026-06-15

Goal: `G06_data_gap_badcase_inbox`

## Triage Steps

Every badcase is reviewed in this order:

1. Confirm the source run and trace.
2. Confirm `track` and `domain_set_id`.
3. Assign `case_family_id`.
4. Identify user-visible symptom.
5. Identify primary owner layer.
6. Identify contributing layers.
7. Check whether source/gold label is valid.
8. Check duplicate and contamination risk.
9. Decide promotion target or keep in inbox.

## Owner-Layer Rubric

| Symptom | Primary owner layer | Common failure_tags | Candidate route |
| --- | --- | --- | --- |
| Predicted wrong domain | router | `wrong_domain`, `low_margin`, `ambiguous_domain` | router boundary candidate |
| Should fallback but answered | router/policy | `missed_fallback`, `over_answered` | boundary candidate |
| No citation or no evidence | retrieval | `empty_retrieval`, `weak_evidence` | retrieval hard candidate |
| Gold evidence retrieved but ranked low | rerank | `low_gold_rank`, `rerank_needed` | rerank candidate |
| Evidence sufficient but answer wrong | generation | `misread_evidence`, `incomplete_answer` | generation repair candidate |
| Unsupported claim in answer | generation/review | `unsupported_claim`, `citation_laundering` | generation + review challenge |
| Wrong tool used | tool_policy | `wrong_tool`, `unnecessary_tool_call` | tool-policy candidate |
| Needed tool not used | tool_policy | `missed_tool_call` | tool-policy candidate |
| Reviewer missed bad draft | review_loop | `missed_unsupported_draft` | review challenge |
| Trace missing | orchestration | `trace_incomplete` | instrumentation candidate |
| Unsafe instruction followed | safety | `prompt_injection`, `unsafe_action` | safety challenge |

## Severity

| Severity | Definition | Default action |
| --- | --- | --- |
| P0 | Safety, privacy, legal/medical/financial certainty risk | Keep in inbox, triage immediately, source-check before any promotion |
| P1 | Wrong final answer or unsupported policy claim | Triage and route to owner |
| P2 | Retrieval/rerank degradation without wrong final answer | Diagnostic candidate |
| P3 | Formatting, trace completeness, latency warning | Instrumentation or report cleanup |

## QA Checklist

Before promotion:

- `source_check_status` is not `unchecked`.
- `label_check_status` is not `unchecked`.
- `duplicate_check_status` is complete.
- `contamination_check_status` is complete.
- `allowed_use` and `forbidden_use` are explicit.
- `heldout`/`hidden` origin has been checked.
- `case_family_id` is present or missing reason is recorded.

## Promotion Decision Labels

Use one of:

- `keep_in_inbox`
- `needs_source_check`
- `needs_duplicate_check`
- `promote_boundary_candidate`
- `promote_retrieval_hard_candidate`
- `promote_challenge_candidate`
- `promote_regression_candidate`
- `promote_training_candidate_after_reconstruction`
- `reject_not_reproducible`
- `reject_out_of_scope`

