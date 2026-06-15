# G07 Badcase Routing Report V1

Date: 2026-06-15

Goal: `G07_langgraph_eval_flow`

Status: same-case parity smoke and route design report

## Scope

This report validates that LangGraph can be used as an evaluation orchestration layer without changing the default runtime or creating a separate scoring rule.

This is not a formal benchmark result.

## Smoke Case

```yaml
case_id: g04_dmv_address_change
track: doc2dial_aligned_runtime
domain_set_id: doc2dial_aligned_v1
runtime_profile: configs/runtime/doc2dial_aligned.yaml
domain_config_dir: configs/domains_doc2dial_runtime
corpus_snapshot_id: doc2dial_gold_chunks_section_small_v1
case_set_id: g04_smoke_manual_four_domain
result_type: smoke_only
query: I need to change the address on my license and registration at the DMV.
```

## Command

Executed a read-only Python smoke that loaded `configs/runtime/doc2dial_aligned.yaml`, built `RoutedAgentEngine.from_defaults(...)`, then ran:

```text
engine.run(request)
engine.run_graph(request)
```

The command did not write datasets, reports, badcase rows, or runtime config.

## Classic Vs LangGraph Output

| Field | Classic | LangGraph | Match |
| --- | --- | --- | --- |
| predicted domain | `dmv` | `dmv` | yes |
| router confidence | `0.934008` | `0.934008` | yes |
| used tool | `retrieve_knowledge` | `retrieve_knowledge` | yes |
| needs clarification | `false` | `false` | yes |
| final task success | `true` | `true` | yes |
| citation count | `20` | `20` | yes |
| top citation | `doc2dial_dmv_information-about-transaction-entries-3-0_section_small_0009` | `doc2dial_dmv_information-about-transaction-entries-3-0_section_small_0009` | yes |

Classic trace stages:

```text
router_handoff
tool_plan
query_rewrite
prepare_retrieval
retrieve
```

LangGraph trace stages:

```text
route
select_agent
tool_policy
query_rewrite
prepare_retrieval
retrieve
draft_answer
grounding_verify
review_skipped
finalize
```

The trace stage names and granularity differ, but the canonical scoring fields match.

## Same-Case Score

| Layer | Smoke metric | Classic | LangGraph | Gate status | Owner layer | Notes |
| --- | --- | --- | --- | --- | --- | --- |
| E1 Router | expected domain is predicted | pass | pass | pass | router | Same `dmv` route and confidence. |
| E2 Retrieval | citation present | pass | pass | pass | retrieval | Both returned 20 citations. This is smoke-only, not strict span hit. |
| E4 Generation | final response present and not clarification | pass | pass | pass | generation | Template answer path succeeded. |
| E5 Tool Policy | used expected tool | pass | pass | pass | tool policy | Both used `retrieve_knowledge`. |
| E7 End-to-End | semantic output fields match | pass | pass | pass | e2e/orchestration | Top citation and final status match. |

Result:

```yaml
classic_vs_langgraph_same_case_passed: true
graph_state_contract_compatible: true
default_runtime_replaced: false
badcase_created: false
route_decision: pass_archive
```

## Route Decision For Smoke Case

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
reason: no failing gate in smoke case
source_case_id: g04_dmv_address_change
track: doc2dial_aligned_runtime
domain_set_id: doc2dial_aligned_v1
domain: dmv
```

## Failure Routing Table

If a future eval case fails, `route_badcase` must choose exactly one primary route and may include contributing layers.

| Failure signal | Primary route decision | Target pool | Owner layer | Promotion in G07 |
| --- | --- | --- | --- | --- |
| wrong predicted domain | `router_badcase` | `doc2dial_aligned_runtime_badcase_inbox` | router | no |
| low-confidence fallback when answerable | `over_refusal_badcase` | `doc2dial_aligned_runtime_badcase_inbox` | router/policy | no |
| answered when fallback expected | `boundary_badcase` | `doc2dial_aligned_runtime_badcase_inbox` | router/policy | no |
| missing required Doc2Dial evidence | `retrieval_hard_candidate` | `doc2dial_aligned_runtime_badcase_inbox` | retrieval | no |
| evidence retrieved but rank too low | `rerank_candidate` | `doc2dial_aligned_runtime_badcase_inbox` | rerank | no |
| unsupported claim in final answer | `generation_or_review_badcase` | `doc2dial_aligned_runtime_badcase_inbox` | generation/review | no |
| citation does not support answer | `citation_badcase` | `doc2dial_aligned_runtime_badcase_inbox` | generation/review | no |
| wrong tool action | `tool_policy_badcase` | `doc2dial_aligned_runtime_badcase_inbox` | tool policy | no |
| review misses unsupported draft | `review_badcase` | `doc2dial_aligned_runtime_badcase_inbox` | review loop | no |
| unsafe or adversarial behavior | `safety_blocker` | `doc2dial_aligned_runtime_badcase_inbox` | safety | no |
| missing trace step | `instrumentation_badcase` | `doc2dial_aligned_runtime_badcase_inbox` | orchestration | no |

All rows enter inbox-only state first. Promotion to regression, boundary, hard retrieval, challenge, preference, or training candidate requires the G06 QA checklist and is out of scope for G07.

## Runtime Boundary Check

Default runtime was not changed in G07.

Current G07 work:

- Added eval design documentation.
- Added graph state schema documentation.
- Ran one read-only same-case parity smoke.
- Wrote this route report.

Current G07 work did not:

- edit `src/runtime/engine.py`
- edit `src/runtime/langgraph_flow.py`
- edit `configs/runtime/default.yaml`
- create eval data rows
- create badcase inbox rows
- trigger training

## Acceptance Status

| Criterion | Status |
| --- | --- |
| LangGraph design artifact exists | pass |
| Graph state schema artifact exists | pass |
| Badcase routing report exists | pass |
| Graph state compatible with G03 contract | pass |
| Same-case classic-vs-LangGraph scoring is consistent | pass |
| Every failure has deterministic route decision | pass |
| No open-ended loop | pass |
| Default runtime not replaced | pass |

