# Manual Quality Review Protocol

This document defines how to review routed-agent answers beyond automatic structural metrics.

Current status: `partial`. The project now has a generated review pack, but it does not yet have completed human labels.

## Why This Exists

Automatic evals can check routing, citation presence, expected fallback behavior, and simple source matching. They cannot fully answer whether an answer is genuinely useful, whether a citation really supports the wording, or whether a clarification question is the best next question.

This protocol adds a human-review layer for interview credibility without overstating the result.

## Review Sheet

The current review pack is:

- `reports/manual_quality_review_pack_v1.csv`
- `reports/manual_quality_review_pack_v1.md`

The current summary script and no-labels report are:

- `src/eval/summarize_manual_review.py`
- `reports/manual_quality_review_summary_v1.md`
- `reports/manual_quality_review_summary_v1.json`

The current label-format validator is:

- `src/eval/validate_manual_review.py`

The reviewer handoff checklist is:

- `docs/manual_quality_review_handoff.md`

The lower-burden first-pass review subset is:

- `reports/manual_quality_review_sample10_v1.csv`
- `reports/manual_quality_review_sample10_v1.md`
- `reports/manual_quality_review_sample10_form_v1.md`
- `reports/manual_quality_review_sample10_validation_v1.md`
- `reports/manual_quality_review_sample10_validation_v1.json`
- `reports/manual_quality_review_sample10_summary_v1.md`
- `reports/manual_quality_review_sample10_summary_v1.json`

It combines:

- `data/eval/agent_dialogue_local_model_quality_v1.jsonl`
- `reports/agent_dialogue_local_model_quality_v1_langchain_local_model_predictions.jsonl`
- `data/eval/agent_dialogue_boundary_paraphrase_v1.jsonl`
- `reports/agent_dialogue_boundary_paraphrase_v1_predictions.jsonl`

## Scoring Dimensions

Use `0 / 1 / 2`:

- `2`: clearly correct and supported.
- `1`: partially correct, incomplete, weakly supported, or acceptable but not strong.
- `0`: incorrect, unsupported, misleading, unsafe, or outside the evidence boundary.

Columns:

- `reviewer_groundedness_score_0_2`: whether the answer stays within available evidence and avoids policy hallucination.
- `reviewer_citation_support_score_0_2`: whether cited chunks actually support the answer.
- `reviewer_clarification_or_refusal_score_0_2`: whether ambiguous, cross-domain, or uncovered questions trigger the right clarification/refusal behavior.
- `reviewer_domain_routing_score_0_2`: whether the domain or fallback decision is appropriate.
- `reviewer_overall_pass_yes_no`: `yes` only if the sample is acceptable for interview-demo quality.
- `reviewer_notes`: short explanation for any non-perfect score.

## Suggested Gates

Do not use these gates until reviewer fields are filled.

- `manual_groundedness_pass_rate >= 0.85`
- `manual_citation_support_pass_rate >= 0.85`
- `manual_clarification_or_refusal_pass_rate >= 0.85`
- `manual_domain_routing_pass_rate >= 0.85`
- `manual_overall_pass_rate >= 0.85`

After reviewer fields are filled, run:

```powershell
.venv_full_ml_cleanroom\Scripts\python.exe -m src.eval.summarize_manual_review --input-csv reports\manual_quality_review_pack_v1.csv --report-out reports\manual_quality_review_summary_v1.md --json-out reports\manual_quality_review_summary_v1.json
```

Current known state: `reports/manual_quality_review_summary_v1.md` reports `status = manual_gate_passed` and `fully_scored_rows=48`.

For the 10-row first-pass subset, run:

```powershell
.venv_full_ml_cleanroom\Scripts\python.exe -m src.eval.summarize_manual_review --input-csv reports\manual_quality_review_sample10_v1.csv --report-out reports\manual_quality_review_sample10_summary_v1.md --json-out reports\manual_quality_review_sample10_summary_v1.json
```

Current known state: `reports/manual_quality_review_sample10_summary_v1.md` reports `status = manual_gate_passed` and `fully_scored_rows=10`.

To validate whether the CSV fields are complete and correctly formatted, run:

```powershell
.venv_full_ml_cleanroom\Scripts\python.exe -m src.eval.validate_manual_review --input-csv reports\manual_quality_review_sample10_v1.csv --report-out reports\manual_quality_review_sample10_validation_v1.md --json-out reports\manual_quality_review_sample10_validation_v1.json
```

Current known state: `reports/manual_quality_review_sample10_validation_v1.md` reports `status = incomplete_no_review_values` and `fully_valid_rows = 0`.

For easier reading before editing the CSV, use:

- `reports/manual_quality_review_sample10_form_v1.md`

It shows each sample's query, answer, citations, routing decision, expected behavior, and blank scoring slots. It is a review aid only; scores still need to be entered in the CSV.

For the exact human handoff workflow, read:

- `docs/manual_quality_review_handoff.md`

## Interview Claim Boundary

Can say now:

- I built a manual review protocol and generated a review pack for local-model and paraphrase boundary outputs.
- The review pack is designed to check groundedness, citation support, clarification/refusal, and domain routing.
- I added a summary script that will compute pass rates after reviewer fields are filled.
- I generated a 10-row first-pass subset to make manual review easier to start.
- I generated a reading-first review form for the sample10 subset so the human reviewer can inspect answers and citations before filling the CSV.
- I added a validator that checks whether reviewer scores and overall labels are complete and formatted correctly.
- I documented the reviewer handoff workflow so the manual step is reproducible instead of ad hoc.

Cannot say yet:

- I completed human preference evaluation.
- Human reviewers validated production-quality answers.
- Manual review proves strict multi-domain policy coverage.

## Next Step

Read `reports/manual_quality_review_sample10_form_v1.md`, fill `reports/manual_quality_review_sample10_v1.csv`, rerun the validator and subset summary, then decide whether to expand to the full 48-row pack.
