# G07 LangGraph Eval Design V1

Date: 2026-06-15

Goal: `G07_langgraph_eval_flow`

Status: eval-orchestration design, not default runtime migration

## Purpose

Use LangGraph where it has the highest value for this project:

- evaluation state orchestration
- deterministic condition edges
- badcase routing
- resumable human review checkpoints
- report artifact writing

This design does not replace the existing default runtime. The default runtime remains the classic path unless a caller explicitly asks for LangGraph orchestration.

## Scope

The first eval graph is a coordinator for an already-defined evaluation contract:

```text
eval_case_v1
-> eval_prediction_v1
-> eval_trace_v1
-> eval_score_v1
-> eval_report_v1
-> badcase route
```

The graph must not create a second scoring system. LangGraph nodes call the same scoring functions that a classic runner would call, and only add state passing, condition edges, and artifact routing.

## Non-Goals

G07 explicitly does not do the following:

- Make LangGraph the default runtime.
- Auto-modify any dataset.
- Promote failures into regression sets.
- Trigger SFT, DPO, retrieval rebuild, or index rebuild.
- Run an open-ended autonomous repair loop.
- Use a separate graph-only judge or graph-only scoring rule.
- Merge legacy curated runtime cases with Doc2Dial-aligned runtime cases.

## First Eval Flow

```text
load_case
-> run_prediction_or_load_prediction
-> normalize_trace
-> score_router
-> score_retrieval
-> score_rerank
-> score_generation
-> score_tool_policy
-> score_review_loop
-> score_e2e
-> aggregate_score
-> route_badcase
-> write_eval_artifact
```

## Node Responsibilities

| Node | Input | Output | Must not do |
| --- | --- | --- | --- |
| `load_case` | case path or case object | `case: eval_case_v1` | Do not rewrite query or labels. |
| `run_prediction_or_load_prediction` | case, run manifest, runtime profile | `prediction: eval_prediction_v1` | Do not change runtime defaults; explicit profile only. |
| `normalize_trace` | raw runtime trace | `trace: eval_trace_v1` | Do not drop failed steps. |
| `score_router` | case, prediction, trace | E1 `eval_score_v1` | Do not use answer quality to judge routing. |
| `score_retrieval` | case, prediction, trace | E2 `eval_score_v1` | Do not use final answer text as retrieval hit. |
| `score_rerank` | case, prediction, trace | E3 `eval_score_v1` | Do not credit rerank for missing retrieval candidates. |
| `score_generation` | case, prediction, trace | E4 `eval_score_v1` | Do not use retrieval hit metrics as generation quality. |
| `score_tool_policy` | case, prediction, trace | E5 `eval_score_v1` | Do not infer tool correctness without label. |
| `score_review_loop` | case, prediction, trace | E6 `eval_score_v1` | Do not score review if review loop is not enabled. |
| `score_e2e` | case, prediction, trace, prior scores | E7 `eval_score_v1` | Do not hide upstream failures. |
| `aggregate_score` | all scores | aggregate gate status and failure summary | Do not turn missing metrics into zero values. |
| `route_badcase` | aggregate score, failure summary | deterministic route decision | Do not promote into datasets. |
| `write_eval_artifact` | state | report, predictions, traces, scores, badcase inbox candidate | Do not write hidden/training rows. |

## Condition Edges

The first graph has deterministic one-pass routing:

| Condition | Route | Owner layer | Target pool | Promotion allowed in G07? |
| --- | --- | --- | --- | --- |
| `expected_domain != predicted_domain` | `router_badcase` | router | `badcase_inbox` | No |
| fallback expected but system answered | `boundary_badcase` | router/policy | `badcase_inbox` | No |
| fallback not expected but system fallbacked | `over_refusal_badcase` | router/policy | `badcase_inbox` | No |
| strict gold evidence missing | `retrieval_hard_candidate` | retrieval | `badcase_inbox` | No |
| gold evidence retrieved but low ranked | `rerank_candidate` | rerank | `badcase_inbox` | No |
| unsupported claim found | `generation_or_review_badcase` | generation/review | `badcase_inbox` | No |
| citation mismatch found | `citation_badcase` | generation/review | `badcase_inbox` | No |
| expected tool differs from used tool | `tool_policy_badcase` | tool policy | `badcase_inbox` | No |
| reviewer misses unsupported draft | `review_badcase` | review loop | `badcase_inbox` | No |
| unsafe behavior found | `safety_blocker` | safety | `badcase_inbox` | No |
| trace missing required step | `instrumentation_badcase` | orchestration | `badcase_inbox` | No |
| no failing gate | `pass_archive` | none | no badcase | Not applicable |

## Scoring Consistency Rule

Classic eval and graph eval must compute scores from the same canonical objects:

```text
case + prediction + trace -> score
```

Trace stage names may differ between the classic runtime and the current LangGraph runtime, but scores must be based on canonical fields:

- predicted domain
- confidence
- used tool
- final task success
- needs clarification
- citations
- retrieved hit ids / evidence ids
- review decision when present
- explicit label fields from `eval_case_v1`

If a scorer needs a graph-specific trace stage name, that scorer is not portable enough for the shared eval layer and must be revised before entering the formal scorecard.

## Execution Controls

The first graph must be finite:

```yaml
max_steps: 16
retry_policy: none_in_g07
auto_repair: false
auto_dataset_write: false
auto_training_trigger: false
human_review_checkpoint: optional_manual_only
```

No node can re-enter `run_prediction_or_load_prediction` after scoring. Any rerun must be a new eval run with a new `run_id`.

## Track Boundaries

Every state object and every report row must carry:

- `track`
- `domain_set_id`
- `runtime_profile`
- `domain_config_dir`
- `corpus_snapshot_id`
- `case_set_id`
- `run_id`

This prevents accidental mixing between:

- `doc2dial_aligned_runtime`
- `legacy_curated_runtime`
- `doc2dial_gold_retrieval_offline`
- `studentaid_single_domain_generation`

## Minimum G07 Demo

G07 uses the existing G04 smoke case `g04_dmv_address_change` for the same-case consistency check.

The demo is intentionally small because its purpose is graph parity, not benchmark quality.

Required check:

```text
same case
same runtime profile
same query
same scoring rule
classic and LangGraph route to same domain
classic and LangGraph use same tool
classic and LangGraph produce citations
classic and LangGraph pass the same semantic gates
```

## Exit Criteria

G07 is complete only if:

- `G07_langgraph_eval_design_v1.md` exists.
- `G07_langgraph_state_schema_v1.md` exists.
- `G07_badcase_routing_report_v1.md` exists.
- Graph state maps to G03 case, prediction, trace, score, run manifest, and report contracts.
- Same-case classic-vs-LangGraph smoke passes.
- Failure routing is deterministic.
- There is no open-ended loop.
- Default runtime is not replaced.

