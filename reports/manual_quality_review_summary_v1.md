# Manual Quality Review Summary v1

Generated date: 2026-05-08
Input CSV: `C:\Users\haolin6\Desktop\new project\reports\manual_quality_review_pack_v1.csv`
Status: `manual_gate_passed`
Ready for verified review-value claim: `True`

## Overall

| Metric | Value |
| --- | --- |
| `total_rows` | `48` |
| `fully_scored_rows` | `48` |
| `overall_labeled_rows` | `48` |
| `overall_passed_rows` | `47` |
| `overall_pass_rate` | `0.9792` |

## Dimensions

| Dimension | Scored Rows | Passed Rows | Pass Rate |
| --- | --- | --- | --- |
| `groundedness` | `48` | `45` | `0.9375` |
| `citation_support` | `48` | `48` | `1.0000` |
| `clarification_or_refusal` | `48` | `46` | `0.9583` |
| `domain_routing` | `48` | `48` | `1.0000` |

## Reviewer Provenance

| Provenance | Rows |
| --- | --- |
| `assistant_assisted_source_check_2026-05-08` | `48` |

## Claim Boundary

- If `fully_scored_rows = 0`, this report only proves that the summarizer works on the current CSV shape.
- A passing summary proves reviewer fields are complete and meet the configured score threshold.
- Do not claim independent human expert review unless reviewer provenance confirms a human reviewer filled or approved the labels.
- A passing summary is still interview-demo evidence, not production policy-expert certification.
