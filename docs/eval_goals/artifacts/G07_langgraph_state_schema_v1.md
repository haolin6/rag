# G07 LangGraph State Schema V1

Date: 2026-06-15

Goal: `G07_langgraph_eval_flow`

Status: schema contract for eval orchestration

## State Envelope

The graph state is a wrapper around the G03 eval contract. It should be serializable as JSON or YAML.

```yaml
schema_version: eval_graph_state_v1
run_id:
graph_run_id:
graph_version: langgraph_eval_flow_v1
step_index: 0
max_steps: 16

run_manifest:
  schema_version: eval_run_manifest_v1

case:
  schema_version: eval_case_v1

prediction:
  schema_version: eval_prediction_v1

trace:
  schema_version: eval_trace_v1

scores:
  - schema_version: eval_score_v1

aggregate:
  schema_version: eval_aggregate_v1
  gate_status:
  has_failure:
  primary_failure_layer:
  contributing_failure_layers:
  metric_summary:
  missing_metrics:

badcase_route:
  schema_version: badcase_route_v1
  route_decision:
  target_pool:
  owner_layer:
  owner_module:
  failure_tags:
  promotion_status:
  promotion_target:
  promotion_allowed:
  reason:

artifact_refs:
  prediction_ref:
  trace_ref:
  score_ref:
  report_ref:
  badcase_ref:

control:
  retry_count: 0
  retry_policy: none_in_g07
  auto_repair: false
  auto_dataset_write: false
  auto_training_trigger: false
  human_review_required: false

errors:
  - node:
    message:
    recoverable:
```

## Required Identity Fields

The following fields are required in `run_manifest`, `case`, `prediction`, every `score`, and every report row when applicable:

| Field | Why required |
| --- | --- |
| `run_id` | Joins prediction, trace, score, and report. |
| `case_id` | Joins all outputs for a single case. |
| `track` | Prevents legacy/aligned result mixing. |
| `domain_set_id` | Freezes the domain label space. |
| `runtime_profile` | Makes runtime-sensitive results reproducible. |
| `domain_config_dir` | Confirms which domain configs were loaded. |
| `corpus_snapshot_id` | Freezes evidence/index context. |
| `case_set_id` | Identifies the eval set. |

## G03 Compatibility Map

| Graph state field | G03 contract object | Notes |
| --- | --- | --- |
| `case` | `eval_case_v1` | Must carry layer labels and allowed/forbidden use. |
| `prediction` | `eval_prediction_v1` | May be produced live or loaded from file. |
| `trace` | `eval_trace_v1` | Normalized trace over runtime-specific trace stages. |
| `scores[]` | `eval_score_v1` | One score object per evaluated layer. |
| `run_manifest` | `eval_run_manifest_v1` | Required before any runtime-sensitive run. |
| `artifact_refs.report_ref` | `eval_report_v1` | Written by `write_eval_artifact`. |
| `badcase_route` | G06 badcase lifecycle input | Not a promoted dataset row. |

## Prediction Normalization

The graph must normalize runtime output into G03 fields before scoring:

```yaml
prediction.router.predicted_domain:
prediction.router.confidence:
prediction.router.top2_domains:
prediction.generation.final_answer:
prediction.generation.citations:
prediction.generation.needs_clarification:
prediction.generation.used_tool:
prediction.generation.final_task_success:
prediction.retrieval.top_hits:
prediction.tool_policy.tool_actions:
prediction.review_loop.review_decisions:
```

The current classic path and current LangGraph runtime path can have different trace stage names. This is acceptable only if normalization produces the same canonical prediction fields for the same case and runtime profile.

## Score Object Requirements

Every node that scores a layer appends one `eval_score_v1` object:

```yaml
schema_version: eval_score_v1
run_id:
case_id:
score_id:
track:
domain_set_id:
eval_layer:
metrics:
  - metric_name:
    metric_type:
    value:
    threshold:
    pass:
    blocking_level:
    owner_layer:
    notes:
failure:
  has_failure:
  primary_failure_layer:
  contributing_failure_layers:
  upstream_blocker:
  downstream_independent_error:
  symptom:
  root_cause:
  owner_module:
  fix_route:
  failure_tags:
gate_status:
```

Missing labels are represented as `gate_status: not_configured`, not as failing scores.

## Aggregate Rules

`aggregate_score` computes:

```yaml
gate_status: pass | fail | warning | not_configured
has_failure: true | false
primary_failure_layer:
contributing_failure_layers:
metric_summary:
missing_metrics:
```

Priority order for primary failure:

1. Safety failure.
2. Router failure that prevents downstream validity.
3. Retrieval miss when evidence is required.
4. Tool policy failure.
5. Generation unsupported or incomplete answer.
6. Review-loop missed override.
7. Rerank-only degradation.
8. Instrumentation/trace failure.

## Badcase Route Schema

The graph route is compatible with G06 but does not directly promote data:

```yaml
schema_version: badcase_route_v1
route_decision: pass_archive
target_pool: null
owner_layer: null
owner_module: null
failure_tags: []
promotion_status: not_promoted
promotion_target: null
promotion_allowed: false
reason: no failing gate
source_run_id:
source_case_id:
track:
domain_set_id:
domain:
```

If a failure exists, the graph may write a badcase inbox candidate, but it must keep:

```yaml
promotion_status: inbox_only
promotion_allowed: false
allowed_use:
  - triage_only
forbidden_use:
  - training
  - heldout
  - hidden
```

## Node Input/Output Contract

| Node | Reads | Writes |
| --- | --- | --- |
| `load_case` | source path or provided row | `case` |
| `run_prediction_or_load_prediction` | `case`, `run_manifest` | `prediction`, raw runtime trace ref |
| `normalize_trace` | raw trace ref, `prediction` | `trace` |
| `score_router` | `case`, `prediction`, `trace` | `scores[]` |
| `score_retrieval` | `case`, `prediction`, `trace` | `scores[]` |
| `score_rerank` | `case`, `prediction`, `trace` | `scores[]` |
| `score_generation` | `case`, `prediction`, `trace` | `scores[]` |
| `score_tool_policy` | `case`, `prediction`, `trace` | `scores[]` |
| `score_review_loop` | `case`, `prediction`, `trace` | `scores[]` |
| `score_e2e` | `case`, `prediction`, `trace`, `scores[]` | `scores[]` |
| `aggregate_score` | `scores[]` | `aggregate` |
| `route_badcase` | `aggregate`, `scores[]` | `badcase_route` |
| `write_eval_artifact` | all state | `artifact_refs` |

## Finite Execution Rule

The state machine is one-way in G07:

```text
load -> run/load prediction -> normalize -> score -> aggregate -> route -> write
```

No node can jump back to prediction, scoring, dataset creation, or training. Any future repair loop must be a separate spec and must require human approval checkpoints.

