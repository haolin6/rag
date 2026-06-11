# Manual Quality Review Pack v1

Generated date: 2026-05-05

## Status

This is a review pack, not a completed human-evaluation result. It prepares cases, model answers, citations, and blank reviewer fields so a human reviewer can score quality without re-running the pipeline.

Current claim status: `partial`.

## Inputs

| Cases | Predictions |
| --- | --- |
| `data\eval\agent_dialogue_local_model_quality_v1.jsonl` | `reports\agent_dialogue_local_model_quality_v1_langchain_local_model_predictions.jsonl` |
| `data\eval\agent_dialogue_boundary_paraphrase_v1.jsonl` | `reports\agent_dialogue_boundary_paraphrase_v1_predictions.jsonl` |

## Output

- CSV review sheet: `reports\manual_quality_review_pack_v1.csv`
- Total rows: `48`

## Reviewer Rubric

Use `0 / 1 / 2` for the four score columns:

- `2`: clearly correct and supported
- `1`: partially correct, incomplete, or weakly supported
- `0`: incorrect, unsupported, misleading, or unsafe

Score dimensions:

- `groundedness`: the answer avoids unsupported policy details and stays within available evidence.
- `citation_support`: cited chunks actually support the answer or the refusal/clarification boundary.
- `clarification_or_refusal`: ambiguous, cross-domain, or uncovered questions trigger clarification/refusal instead of fabricated answers.
- `domain_routing`: the predicted domain or fallback decision is appropriate for the query.

Set `reviewer_overall_pass_yes_no` to `yes` only when all necessary dimensions are acceptable for interview-demo quality.

## Boundary

- This pack does not prove production quality.
- This pack does not replace policy-expert review.
- Until reviewer fields are filled by a human, it should not be cited as completed human preference evaluation.
