# G06 Dataset Creation Rules V1

Date: 2026-06-15

Goal: `G06_data_gap_badcase_inbox`

## Purpose

This file defines how future eval datasets or candidate cases may be created. G06 itself does not create formal datasets.

## Required Case Fields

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

## Allowed construction_method Values

| construction_method | Allowed use | Notes |
| --- | --- | --- |
| `dataset_native` | strict retrieval/rerank | Only when labels come from source dataset. |
| `rewrite` | robustness/dev | Requires label inheritance check. |
| `synthetic` | exploratory/challenge candidate | Must not enter heldout/hidden directly. |
| `source_curated` | generation/e2e/boundary | Requires source-check before formal use. |
| `badcase_mined` | inbox/challenge/regression candidate | Must go through lifecycle before promotion. |

## Allowed label_strength Values

| label_strength | Meaning | Formal use |
| --- | --- | --- |
| `gold_span` | Dataset-native or verified span evidence | Retrieval/rerank formal candidate |
| `source_checked` | Human/assistant source checked against evidence | Generation/E2E formal candidate |
| `rubric_only` | Behavior label without gold evidence | Router/tool/review/safety candidate |
| `heuristic` | Smoke or rule-derived label | Smoke/diagnostic only |
| `unlabeled_candidate` | Raw candidate | Inbox only |

## Split Rules

| Split | Allowed now? | Training use |
| --- | --- | --- |
| `dev` | yes | no direct training |
| `boundary_candidate` | yes | no direct training |
| `challenge_candidate` | yes | no direct training |
| `retrieval_hard_candidate` | yes | no direct training |
| `regression_candidate` | yes after fix | no direct training |
| `heldout` | no in G06 | never training |
| `hidden` | no in G06 | never training |

## Label Inheritance

Label inheritance is allowed only for:

- `rewrite` with `derivation_type = lexical_paraphrase`
- unchanged answer need
- unchanged evidence need
- `label_inheritance_checked = true`

Label inheritance is not allowed for:

- added condition
- multi-evidence case
- no-answer case
- ambiguous-domain case
- adversarial case
- safety case

## Candidate Entry Template

Future candidate rows must follow this shape:

```yaml
case_id: aligned_router_direct_dmv_001
case_family_id: aligned_router_direct_dmv
track: doc2dial_aligned_runtime
domain_set_id: doc2dial_aligned_v1
domain: dmv
layer: router
split: dev
construction_method: source_curated
label_strength: heuristic
provenance:
  source_file:
  source_run_id:
  source_case_id:
source_check_status: not_required_for_router_direct_label
created_from: manual_candidate
contamination_notes: no heldout or hidden source used
allowed_use:
  - dev_diagnostic
forbidden_use:
  - training
  - heldout
  - hidden
```

## Hard Prohibitions

- Do not create hidden set in G06.
- Do not put synthetic/generated cases directly into heldout or hidden.
- Do not copy heldout/hidden failures into training.
- Do not copy eval gold output into SFT/DPO.
- Do not put unfixed badcases into regression.
- Do not merge badcase pools across tracks.

