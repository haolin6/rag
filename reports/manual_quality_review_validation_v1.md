# Manual Review Validation v1

Generated date: 2026-05-08
Input CSV: `C:\Users\haolin6\Desktop\new project\reports\manual_quality_review_pack_v1.csv`
Status: `complete_valid_review_values`

## Summary

| Metric | Value |
| --- | --- |
| `total_rows` | `48` |
| `fully_valid_rows` | `48` |
| `rows_with_provenance` | `48` |
| `rows_with_any_review_value` | `48` |
| `rows_with_missing_values` | `0` |
| `rows_with_invalid_values` | `0` |
| `rows_with_warnings` | `0` |
| `missing_columns` | n/a |

## Row Checks

| Row | Case ID | Fully Valid | Missing Fields | Invalid Fields | Warnings |
| --- | --- | --- | --- | --- | --- |
| `2` | `local_quality_v1_001` | `True` | n/a | n/a | n/a |
| `3` | `local_quality_v1_002` | `True` | n/a | n/a | n/a |
| `4` | `local_quality_v1_003` | `True` | n/a | n/a | n/a |
| `5` | `local_quality_v1_004` | `True` | n/a | n/a | n/a |
| `6` | `local_quality_v1_005` | `True` | n/a | n/a | n/a |
| `7` | `local_quality_v1_006` | `True` | n/a | n/a | n/a |
| `8` | `local_quality_v1_007` | `True` | n/a | n/a | n/a |
| `9` | `local_quality_v1_008` | `True` | n/a | n/a | n/a |
| `10` | `local_quality_v1_009` | `True` | n/a | n/a | n/a |
| `11` | `local_quality_v1_010` | `True` | n/a | n/a | n/a |
| `12` | `local_quality_v1_011` | `True` | n/a | n/a | n/a |
| `13` | `local_quality_v1_012` | `True` | n/a | n/a | n/a |
| `14` | `local_quality_v1_013` | `True` | n/a | n/a | n/a |
| `15` | `local_quality_v1_014` | `True` | n/a | n/a | n/a |
| `16` | `local_quality_v1_015` | `True` | n/a | n/a | n/a |
| `17` | `local_quality_v1_016` | `True` | n/a | n/a | n/a |
| `18` | `local_quality_v1_017` | `True` | n/a | n/a | n/a |
| `19` | `local_quality_v1_018` | `True` | n/a | n/a | n/a |
| `20` | `local_quality_v1_019` | `True` | n/a | n/a | n/a |
| `21` | `local_quality_v1_020` | `True` | n/a | n/a | n/a |
| `22` | `local_quality_v1_021` | `True` | n/a | n/a | n/a |
| `23` | `local_quality_v1_022` | `True` | n/a | n/a | n/a |
| `24` | `local_quality_v1_023` | `True` | n/a | n/a | n/a |
| `25` | `local_quality_v1_024` | `True` | n/a | n/a | n/a |
| `26` | `local_quality_v1_025` | `True` | n/a | n/a | n/a |
| `27` | `local_quality_v1_026` | `True` | n/a | n/a | n/a |
| `28` | `local_quality_v1_027` | `True` | n/a | n/a | n/a |
| `29` | `local_quality_v1_028` | `True` | n/a | n/a | n/a |
| `30` | `local_quality_v1_029` | `True` | n/a | n/a | n/a |
| `31` | `local_quality_v1_030` | `True` | n/a | n/a | n/a |
| `32` | `local_quality_v1_031` | `True` | n/a | n/a | n/a |
| `33` | `local_quality_v1_032` | `True` | n/a | n/a | n/a |
| `34` | `boundary_para_v1_001` | `True` | n/a | n/a | n/a |
| `35` | `boundary_para_v1_002` | `True` | n/a | n/a | n/a |
| `36` | `boundary_para_v1_003` | `True` | n/a | n/a | n/a |
| `37` | `boundary_para_v1_004` | `True` | n/a | n/a | n/a |
| `38` | `boundary_para_v1_005` | `True` | n/a | n/a | n/a |
| `39` | `boundary_para_v1_006` | `True` | n/a | n/a | n/a |
| `40` | `boundary_para_v1_007` | `True` | n/a | n/a | n/a |
| `41` | `boundary_para_v1_008` | `True` | n/a | n/a | n/a |
| `42` | `boundary_para_v1_009` | `True` | n/a | n/a | n/a |
| `43` | `boundary_para_v1_010` | `True` | n/a | n/a | n/a |
| `44` | `boundary_para_v1_011` | `True` | n/a | n/a | n/a |
| `45` | `boundary_para_v1_012` | `True` | n/a | n/a | n/a |
| `46` | `boundary_para_v1_013` | `True` | n/a | n/a | n/a |
| `47` | `boundary_para_v1_014` | `True` | n/a | n/a | n/a |
| `48` | `boundary_para_v1_015` | `True` | n/a | n/a | n/a |
| `49` | `boundary_para_v1_016` | `True` | n/a | n/a | n/a |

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
