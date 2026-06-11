# Manual Review Validation v1

Generated date: 2026-05-08
Input CSV: `C:\Users\haolin6\Desktop\new project\reports\manual_quality_review_sample10_v1.csv`
Status: `complete_valid_review_values`

## Summary

| Metric | Value |
| --- | --- |
| `total_rows` | `10` |
| `fully_valid_rows` | `10` |
| `rows_with_provenance` | `10` |
| `rows_with_any_review_value` | `10` |
| `rows_with_missing_values` | `0` |
| `rows_with_invalid_values` | `0` |
| `rows_with_warnings` | `0` |
| `missing_columns` | n/a |

## Row Checks

| Row | Case ID | Fully Valid | Missing Fields | Invalid Fields | Warnings |
| --- | --- | --- | --- | --- | --- |
| `2` | `local_quality_v1_001` | `True` | n/a | n/a | n/a |
| `3` | `local_quality_v1_003` | `True` | n/a | n/a | n/a |
| `4` | `local_quality_v1_004` | `True` | n/a | n/a | n/a |
| `5` | `local_quality_v1_006` | `True` | n/a | n/a | n/a |
| `6` | `local_quality_v1_008` | `True` | n/a | n/a | n/a |
| `7` | `boundary_para_v1_001` | `True` | n/a | n/a | n/a |
| `8` | `boundary_para_v1_003` | `True` | n/a | n/a | n/a |
| `9` | `boundary_para_v1_011` | `True` | n/a | n/a | n/a |
| `10` | `boundary_para_v1_014` | `True` | n/a | n/a | n/a |
| `11` | `boundary_para_v1_012` | `True` | n/a | n/a | n/a |

## How To Interpret

- `incomplete_no_review_values`: the review sheet is structurally valid, but no human labels have been filled.
- `incomplete_review_values`: some labels exist, but at least one required reviewer field is missing.
- `invalid_review_values`: at least one label is outside the accepted values.
- `complete_valid_review_values`: every row has valid reviewer scores and overall labels.

## Claim Boundary

- This validation report checks label completeness and format only.
- It does not judge whether the human labels themselves are correct.
- A complete validation report must still be paired with the summary pass rates before claiming completed quality review.
- Do not claim independent human expert review unless reviewer provenance confirms a human reviewer filled or approved the labels.
