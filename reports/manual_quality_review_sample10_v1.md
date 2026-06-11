# Manual Quality Review Sample10 v1

Generated date: 2026-05-08

## Status

This is a prioritized subset for human review. It is not a completed human-review result.

## Input And Output

- Input CSV: `C:\Users\haolin6\Desktop\new project\reports\manual_quality_review_pack_v1.csv`
- Output CSV: `C:\Users\haolin6\Desktop\new project\reports\manual_quality_review_sample10_v1.csv`
- Selected rows: `10`
- Preserved reviewed rows from existing output: `10`

## Selected Cases

| Case ID | Expected Domain | Used Tool | Reason |
| --- | --- | --- | --- |
| `local_quality_v1_001` | `studentaid` | `retrieve_knowledge` | StudentAid retrieval answer with policy citation. |
| `local_quality_v1_003` | `studentaid` | `query_application_status` | StudentAid status query that should clarify instead of hallucinating account status. |
| `local_quality_v1_004` | `ssa` | `retrieve_knowledge` | SSA retrieval answer with simple factual policy boundary. |
| `local_quality_v1_006` | `irs` | `retrieve_knowledge` | IRS retrieval answer about payment plan types. |
| `local_quality_v1_008` | `medicare` | `retrieve_knowledge` | Medicare retrieval answer about late enrollment penalty. |
| `boundary_para_v1_001` | `fallback` | `ask_clarification` | Colloquial SSA plus Medicare cross-domain fallback. |
| `boundary_para_v1_003` | `fallback` | `ask_clarification` | IRS plus FAFSA misleading cross-domain relationship. |
| `boundary_para_v1_011` | `fallback` | `ask_clarification` | Consumer refund query with misleading IRS keyword. |
| `boundary_para_v1_014` | `fallback` | `ask_clarification` | Medigap overseas emergency unsupported-adjacent fallback. |
| `boundary_para_v1_012` | `medicare` | `retrieve_knowledge` | Typo and COBRA/Medicare SEP retrieval answer. |

## Reviewer Instruction

Fill the same reviewer columns used by the full review pack:

- `reviewer_groundedness_score_0_2`
- `reviewer_citation_support_score_0_2`
- `reviewer_clarification_or_refusal_score_0_2`
- `reviewer_domain_routing_score_0_2`
- `reviewer_overall_pass_yes_no`
- `reviewer_notes`

Then summarize only this subset with:

```powershell
.venv_full_ml_cleanroom\Scripts\python.exe -m src.eval.summarize_manual_review --input-csv reports\manual_quality_review_sample10_v1.csv --report-out reports\manual_quality_review_sample10_summary_v1.md --json-out reports\manual_quality_review_sample10_summary_v1.json
```

## Claim Boundary

- This subset is a lower-burden entry point for human review.
- If the output CSV already exists, reviewer columns are preserved for matching `case_id` rows.
- It does not replace the 48-row full review pack.
- Until reviewer fields are filled, it cannot be cited as completed human review.
