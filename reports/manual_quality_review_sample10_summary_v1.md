# Manual Quality Review Summary v1

Generated date: 2026-05-08
Input CSV: `C:\Users\haolin6\Desktop\new project\reports\manual_quality_review_sample10_v1.csv`
Status: `manual_gate_passed`
Ready for verified review-value claim: `True`

## Overall

| Metric | Value |
| --- | --- |
| `total_rows` | `10` |
| `fully_scored_rows` | `10` |
| `overall_labeled_rows` | `10` |
| `overall_passed_rows` | `10` |
| `overall_pass_rate` | `1.0000` |

## Dimensions

| Dimension | Scored Rows | Passed Rows | Pass Rate |
| --- | --- | --- | --- |
| `groundedness` | `10` | `9` | `0.9000` |
| `citation_support` | `10` | `10` | `1.0000` |
| `clarification_or_refusal` | `10` | `9` | `0.9000` |
| `domain_routing` | `10` | `10` | `1.0000` |

## Reviewer Provenance

| Provenance | Rows |
| --- | --- |
| `assistant_assisted_source_check_2026-05-08` | `10` |

## Claim Boundary

- If `fully_scored_rows = 0`, this report only proves that the summarizer works on the current CSV shape.
- A passing summary proves reviewer fields are complete and meet the configured score threshold.
- Do not claim independent human expert review unless reviewer provenance confirms a human reviewer filled or approved the labels.
- A passing summary is still interview-demo evidence, not production policy-expert certification.
