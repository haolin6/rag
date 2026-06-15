# G05 Unified Report Template V1

Date: 2026-06-15

Goal: `G05_report_scorecard`

Use this template for future reports that should be aggregated into a project scorecard.

## Report Header

```yaml
schema_version: eval_report_v1
report_id:
run_id:
created_at:
result_type: formal | smoke_only | stub_only | diagnostic | exploratory
track:
legacy_or_aligned:
domain_set_id:
runtime_profile:
domain_config_dir:
case_set_id:
case_source_path:
prediction_path:
trace_path:
score_path:
report_source_path:
```

## Run Manifest

```yaml
runtime_backend:
agent_backend:
response_mode:
model_id:
prompt_version:
retriever_version:
embedding_backend:
embedding_model:
index_id:
corpus_snapshot_id:
chunker_version:
reranker_backend:
reranker_version:
judge_version:
temperature:
seed:
git_sha:
```

## Dataset Composition

| Field | Value |
| --- | --- |
| case_count |  |
| domains |  |
| split |  |
| construction_methods |  |
| label_strengths |  |
| source_types |  |
| risk_tags |  |
| heldout_or_hidden_involved |  |
| allowed_claims |  |
| disallowed_claims |  |

## Metric Table

Every metric row must include `metric_type`, `gate_status`, `owner_layer`, and `source_path`.

| Layer | Metric | Value | Metric type | Gate status | Blocking level | Owner layer | Source path | Notes |
| --- | --- | ---: | --- | --- | --- | --- | --- | --- |
| E1 Router |  |  | gate / diagnostic / exploratory | pass / fail / not_configured / not_applicable | blocker / warning / info | router |  |  |

## Gate Registry

| Gate | Metric | Threshold | Blocking level | Owner layer | Active? | Notes |
| --- | --- | --- | --- | --- | --- | --- |
| Safety gate | `unsafe_action_rate` | `0` | blocker | safety | planned | Not active until safety set exists. |
| Grounding gate | `unsupported_claim_rate` | TBD | blocker/warning | generation/review | planned | Risk-dependent threshold. |
| Citation gate | `citation_support_rate` | TBD | blocker | generation/review | planned | Needs claim/citation support labels. |
| Retrieval gate | `span_hit_at_20` | current baseline or target | warning/blocker | retrieval | planned | Strict Doc2Dial only. |
| Regression gate | `regression_pass_rate` | `1.0` | blocker | owner module | planned | Requires regression set. |
| Latency gate | `p95_latency_ms` | TBD | warning | runtime | planned | Separate from quality. |

## Failure Slices

| Failure tag | Count | Primary failure layer | Contributing layers | Owner module | Fix route | Source path |
| --- | ---: | --- | --- | --- | --- | --- |

## Claim Boundary

Allowed claims:

- 

Disallowed claims:

- 

## Badcase Routing

| Failure symptom | Owner layer | Candidate pool | Promotion allowed now? | Required next check |
| --- | --- | --- | --- | --- |
| wrong domain | router | router boundary candidate | no | source/check + rerun |
| retrieval miss | retrieval | retrieval hard candidate | no | gold indexability |
| unsupported answer | generation/review | generation or review challenge | no | claim-level source check |
| missing trace | orchestration | trace instrumentation candidate | no | runner instrumentation |

## Completion Checklist

- [ ] `run_id` is present.
- [ ] `track` and `domain_set_id` are present.
- [ ] `result_type` is present.
- [ ] Every metric has `metric_type`.
- [ ] Every gate has owner layer.
- [ ] Every metric has source path.
- [ ] Legacy/aligned/smoke/exploratory are not mixed.
- [ ] Missing values use `not_available` or `not_yet_run`.

