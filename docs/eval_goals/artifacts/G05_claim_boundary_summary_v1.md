# G05 Claim Boundary Summary V1

Date: 2026-06-15

Goal: `G05_report_scorecard`

## Verified Current Claims

These claims are supported by current artifacts.

| Claim | Evidence | Boundary |
| --- | --- | --- |
| The repo has a legacy four-domain routed-agent demo. | `AGENTS.md`, `configs/runtime/default.yaml`, `configs/domains/*.yaml` | Domains are `studentaid/ssa/irs/medicare`. |
| A Doc2Dial-aligned runtime profile exists. | `configs/runtime/doc2dial_aligned.yaml`, `configs/domains_doc2dial_runtime/*.yaml` | New profile, not default replacement. |
| The aligned profile can load four domains and run a thin route/retrieval path. | `docs/eval_goals/artifacts/G02_runtime_alignment_smoke.md`, `docs/eval_goals/artifacts/G04_thin_slice_report_v1.md` | Smoke only. |
| Doc2Dial retrieval gold eval exists for `dmv/ssa/studentaid/va`. | `data/eval/doc2dial_gold_retrieval_validation_v1.jsonl`, `reports/experiments/doc2dial_gold/retrieval_ablation/comparison.csv` | Retrieval/rerank only, not generation quality. |
| Generation SFT/DPO evidence is single-domain centered. | `reports/round4_sft_heldout_v2_metrics.json`, `reports/round4_sft_plus_dpo_heldout_v2_metrics.json`, `reports/preference_eval_round4_vs_dpo_metrics.json` | Studentaid-centered answer/preference evidence. |
| Review-loop evidence exists for deterministic reviewer agents. | `data/eval/multiagent_review_v1.jsonl`, `reports/multiagent_review_v1_report.csv` | Not production autonomous multi-agent platform. |

## Smoke-Only Claims

Allowed:

- The aligned runtime profile can be selected.
- The aligned domain configs can be loaded.
- A four-case aligned thin slice can route, retrieve, generate a template answer, and record trace stages.

Not allowed:

- The aligned runtime has a formal baseline.
- The aligned runtime has strong answer quality.
- The aligned runtime has passed review-loop or safety gates.

## Legacy-Only Claims

Allowed:

- The GitHub demo can be described as a routed-agent RAG demo over `studentaid/ssa/irs/medicare`.
- Legacy router, agent dialogue, tool-policy, and review-loop reports can support demo-level claims.

Not allowed:

- Legacy `irs/medicare` results cannot be called Doc2Dial gold-domain results.
- Legacy scorecard rows cannot be merged into the aligned main scorecard.

## Retrieval-Only Claims

Allowed:

- Doc2Dial gold retrieval is evaluated with strict span/doc matching.
- TF-IDF and rerank variants have retrieval/rerank metrics in existing reports.

Not allowed:

- Retrieval hit metrics cannot be used as answer correctness.
- `id_sp` or `span_ids` without matching `doc_id` cannot be counted as a strict hit.

## Generation/Preference Claims

Allowed:

- SFT learns grounded answer style on the current studentaid-centered data.
- DPO/preference metrics are pairwise or heuristic signals.

Not allowed:

- Do not claim full four-domain SFT/DPO training coverage.
- Do not claim DPO preference metrics are independent human expert evaluation.
- Do not merge `grounded_correct_rate` with retrieval `span_hit_at_20`.

## Design-Only Claims

These are not implemented as formal systems yet:

- Complete aligned router benchmark.
- Complete aligned E2E benchmark.
- Aligned review-loop challenge benchmark.
- Safety/adversarial RAG benchmark.
- Automated LangGraph badcase workflow.
- Automatic promotion of badcases to regression/training.
- Hidden set contamination governance.

## Interview-Safe One-Liner

The safe explanation is:

> I separated the evaluation into track-specific scorecards. The current GitHub demo remains a legacy four-domain routed-agent demo, while the new Doc2Dial-aligned runtime profile gives a consistent path for future formal eval over `dmv/ssa/studentaid/va`. Existing Doc2Dial reports support retrieval/rerank claims, existing SFT/DPO reports support studentaid-centered generation/preference claims, and G02/G04 only prove aligned runtime smoke wiring, not formal quality.

