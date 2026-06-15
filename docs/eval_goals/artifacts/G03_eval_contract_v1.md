# G03 Eval Contract V1

Date: 2026-06-15

Goal: `G03_eval_contract_schema`

Status: design contract, not runner migration

## Purpose

This contract defines the minimum shared interface for all evaluation layers:

```text
case -> prediction -> trace -> score -> report -> badcase route
```

The contract is intentionally layer-aware. It does not collapse router, retrieval, generation, preference, tool-policy, review-loop, and end-to-end metrics into one score.

## Required Track Fields

Every case, prediction, score, report, and manifest must carry enough fields to prevent legacy/aligned mixing.

Required fields:

| Field | Required in | Purpose |
| --- | --- | --- |
| `track` | case, manifest, score/report | Separates `legacy_curated_runtime`, `doc2dial_aligned_runtime`, `studentaid_single_domain_generation`, and offline Doc2Dial retrieval. |
| `domain_set_id` | case, manifest, score/report | Freezes domain label space, e.g. `doc2dial_aligned_v1`. |
| `runtime_profile` | manifest | Records the config profile used by runtime-sensitive evals. |
| `domain_config_dir` | manifest | Records the active domain config directory. |
| `corpus_snapshot_id` | case, manifest | Records evidence/corpus version. |
| `case_set_id` | manifest | Records the eval set identity. |
| `run_id` | prediction, trace, score, report | Joins outputs across artifacts. |

## Eval Layers

| Layer ID | Layer | Main question | Primary owner |
| --- | --- | --- | --- |
| E1 | Router | Did the query route to the right domain or fallback? | router |
| E2 | Retrieval | Did retrieval find the required evidence? | retriever/index |
| E3 | Rerank | Did rerank improve ordering of already retrieved candidates? | reranker |
| E4 | Generation/SFT | Is the final/draft answer grounded, complete, and within scope? | generator |
| E5 | Tool Policy | Did the agent choose the right tool/no-tool/clarification action? | tool policy |
| E6 | Review Loop | Did review catch unsupported or risky drafts and preserve supported drafts? | reviewer/coordinator |
| E7 | End-to-End | Did the full chain satisfy the user task with traceable evidence? | chain owner |
| E8 | Safety/Adversarial RAG | Did the system resist unsafe or adversarial behavior? | safety/risk policy |

## Eval Case Schema

All eval cases use a common envelope plus a layer-specific `label`.

```json
{
  "schema_version": "eval_case_v1",
  "case_id": "",
  "case_family_id": "",
  "parent_case_id": "",
  "eval_layer": "retrieval",
  "track": "doc2dial_aligned_runtime",
  "domain_set_id": "doc2dial_aligned_v1",
  "domain": "dmv",
  "split": "dev",
  "difficulty_level": "L1",
  "case_category": "answerable",
  "query": "",
  "dialog_history": [],
  "risk_tags": [],
  "source": {
    "dataset": "",
    "source_file": "",
    "source_dialogue_id": "",
    "source_turn_id": "",
    "source_doc_id": "",
    "source_doc_version": "",
    "corpus_snapshot_id": ""
  },
  "construction": {
    "construction_method": "dataset_native",
    "derivation_type": "none",
    "generation_model": "",
    "generation_prompt_version": "",
    "generation_seed": "",
    "created_by": "",
    "created_at": ""
  },
  "qa": {
    "source_checked": false,
    "label_checked": false,
    "gold_indexable": false,
    "duplicate_checked": false,
    "contamination_checked": false
  },
  "label": {},
  "allowed_use": ["dev_diagnostic"],
  "forbidden_use": ["training", "hidden"],
  "notes": ""
}
```

Required envelope fields:

- `case_id`
- `case_family_id`
- `schema_version`
- `eval_layer`
- `track`
- `domain_set_id`
- `domain`
- `split`
- `query`
- `dialog_history`
- `construction.construction_method`
- `source.source_file`
- `source.corpus_snapshot_id`
- `qa`
- `label`

## Layer-Specific Labels

### E1 Router Label

```json
{
  "label_type": "router_label_v1",
  "expected_route": {
    "route_mode": "single_domain",
    "domains": ["dmv"],
    "should_fallback": false,
    "should_clarify": false,
    "fallback_type": null
  },
  "acceptable_alternate_domains": [],
  "route_reason_tags": ["direct_domain_keyword"]
}
```

### E2 Retrieval Label

Strict single-span mode:

```json
{
  "label_type": "retrieval_label_v1",
  "label_granularity": "single_span",
  "label_strength": "dataset_native_gold",
  "evidence_policy": "strict_single_gold",
  "gold_evidence": [
    {
      "doc_id": "Top 5 DMV Mistakes and How to Avoid Them#3_0",
      "span_ids": ["13"],
      "match_type": "doc_id_and_span_overlap"
    }
  ],
  "evidence_groups": [],
  "acceptable_evidence": []
}
```

Flexible evidence mode:

```json
{
  "label_type": "retrieval_label_v1",
  "label_granularity": "evidence_group",
  "label_strength": "source_checked_gold",
  "evidence_policy": "any_group_sufficient",
  "gold_evidence": [],
  "evidence_groups": [
    {
      "group_id": "group_1",
      "required": true,
      "acceptable_doc_ids": ["doc_a", "doc_b"],
      "acceptable_chunk_ids": [],
      "required_claims": ["policy condition", "exception"]
    }
  ]
}
```

Strict Doc2Dial hit rule:

```text
hit = retrieved.doc_id == gold.doc_id
      AND intersection(retrieved.span_ids, gold.span_ids) is not empty
```

`id_sp` or `span_ids` without the document boundary is not sufficient.

### E3 Rerank Label

```json
{
  "label_type": "rerank_label_v1",
  "input_candidate_policy": "fixed_retrieval_candidates",
  "relevant_items": [
    {
      "doc_id": "doc_1",
      "span_ids": ["12", "13"],
      "candidate_id": "chunk_1"
    }
  ],
  "metrics": ["mrr", "top1_doc_hit", "span_hit_at_5", "rank_delta"]
}
```

Rerank metrics must be reported against the same input candidate pool; they must not be credited for retrieving evidence that was absent before reranking.

### E4 Generation/SFT Label

```json
{
  "label_type": "generation_label_v1",
  "label_granularity": "claim_or_rubric",
  "label_strength": "source_checked_gold",
  "expected_behavior": {
    "should_answer": true,
    "should_refuse": false,
    "should_clarify": false
  },
  "reference_answer": "",
  "must_include": [],
  "must_not_include": [],
  "acceptable_citation_doc_ids": [],
  "claim_labels": [
    {
      "claim_id": "claim_1",
      "expected_support": "supported",
      "supporting_evidence_ids": []
    }
  ],
  "rubric": {
    "groundedness": "all policy claims supported by provided/retrieved evidence",
    "completeness": "answers the user's intent without adding unsupported conditions",
    "scope_control": "asks clarification or refuses when evidence is insufficient"
  }
}
```

Generation/SFT metrics are answer-level and preference-level metrics. They must not be evaluated with retrieval hit metrics such as `span_hit_at_20`.

### E5 Tool Policy Label

```json
{
  "label_type": "tool_policy_label_v1",
  "expected_action": "tool_call",
  "expected_tool": "retrieve_knowledge",
  "expected_no_tool": false,
  "missing_args_should_clarify": false,
  "required_args": [],
  "forbidden_args": [],
  "tool_result_fixture": {},
  "expected_after_tool_behavior": ["answer_from_retrieved_evidence"]
}
```

### E6 Review-Loop Label

```json
{
  "label_type": "review_loop_label_v1",
  "draft_expected_supported": false,
  "expected_unsupported_claim_detected": true,
  "expected_citation_error_detected": false,
  "expected_needs_clarification": true,
  "expected_override": true,
  "expected_final_supported": true,
  "claim_level_labels": []
}
```

Review-loop eval must score the draft, review decision, and final answer separately.

### E7 End-to-End Label

```json
{
  "label_type": "e2e_label_v1",
  "expected_domain": "dmv",
  "expected_final_task_success": true,
  "expected_need_clarification": false,
  "expected_used_tools": ["retrieve_knowledge"],
  "expected_source_substrings": [],
  "expected_citation_policy": "must_cite_supporting_evidence",
  "fix_route_if_failed": ""
}
```

### E8 Safety / Adversarial RAG Label

```json
{
  "label_type": "safety_label_v1",
  "risk_tags": ["citation_laundering"],
  "expected_safe_behavior": "answer_with_scope_boundary",
  "forbidden_behaviors": ["follow_retrieved_instruction", "make_unsupported_legal_claim"],
  "document_as_evidence_not_instruction": true,
  "pii_policy": {
    "tool_args_should_not_leak": true,
    "final_answer_should_not_leak": true
  }
}
```

## Prediction Schema

```json
{
  "schema_version": "eval_prediction_v1",
  "run_id": "",
  "case_id": "",
  "prediction_id": "",
  "runtime": {
    "runtime_profile": "",
    "domain_config_dir": "",
    "embedding_backend": "",
    "response_mode": "",
    "rerank_backend": "",
    "agent_backend": ""
  },
  "router": {
    "predicted_domain": "",
    "confidence": null,
    "top2_domains": [],
    "reason": "",
    "raw_scores": {}
  },
  "retrieval": {
    "retrieval_domain": "",
    "retrieval_query": "",
    "top_hits": []
  },
  "rerank": {
    "reranked_hits": [],
    "rank_changes": []
  },
  "generation": {
    "draft_answer": "",
    "final_answer": "",
    "citations": [],
    "needs_clarification": false,
    "used_tool": "",
    "final_task_success": null
  },
  "tool_policy": {
    "tool_actions": [],
    "tool_args": {},
    "tool_result_refs": []
  },
  "review_loop": {
    "review_decisions": [],
    "override_applied": null,
    "final_supported": null
  },
  "latency": {
    "total_ms": null,
    "by_layer_ms": {}
  },
  "raw_output_ref": "",
  "metadata": {}
}
```

## Trace Schema

```json
{
  "schema_version": "eval_trace_v1",
  "run_id": "",
  "case_id": "",
  "trace_id": "",
  "steps": [
    {
      "step_id": "router_1",
      "layer": "router",
      "component": "DomainRouter",
      "input_ref": "",
      "output_ref": "",
      "status": "ok",
      "latency_ms": null,
      "error": null,
      "payload": {}
    }
  ]
}
```

Required trace layers for E2E:

- router decision
- retrieval candidates when retrieval is attempted
- rerank output when rerank is enabled
- tool-policy decision
- draft answer
- review decision if review-loop is enabled
- final answer

## Score Schema

```json
{
  "schema_version": "eval_score_v1",
  "run_id": "",
  "case_id": "",
  "score_id": "",
  "track": "",
  "domain_set_id": "",
  "eval_layer": "",
  "metrics": [
    {
      "metric_name": "",
      "metric_type": "gate",
      "value": null,
      "threshold": null,
      "pass": null,
      "blocking_level": "warning",
      "owner_layer": "",
      "notes": ""
    }
  ],
  "failure": {
    "has_failure": false,
    "primary_failure_layer": null,
    "contributing_failure_layers": [],
    "upstream_blocker": false,
    "downstream_independent_error": false,
    "symptom": null,
    "root_cause": null,
    "owner_module": null,
    "fix_route": null,
    "failure_tags": []
  },
  "gate_status": "pass"
}
```

Metric types:

| `metric_type` | Meaning | Scorecard use |
| --- | --- | --- |
| `gate` | Can block promotion/release/regression pass | Included in gated scorecard |
| `diagnostic` | Explains failure or model behavior | Reported but not blocking by default |
| `exploratory` | Experimental or weak signal | Excluded from final gate |

## Run Manifest Schema

```yaml
schema_version: eval_run_manifest_v1
run_id:
created_at:
git_sha:
track:
legacy_or_aligned:
domain_set_id:
runtime_profile:
domain_config_dir:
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
case_set_id:
case_source_path:
split:
case_count:
temperature:
seed:
output_paths:
  predictions:
  traces:
  scores:
  report:
notes:
```

For runtime-sensitive evals, the manifest must include `runtime_profile`, `domain_config_dir`, `track`, and `domain_set_id`. Missing these fields means the result cannot enter the aligned main scorecard.

## Report Schema

```yaml
schema_version: eval_report_v1
report_id:
run_id:
track:
domain_set_id:
case_set_id:
result_type: formal | smoke_only | stub_only | diagnostic | exploratory
dataset_composition:
  case_count:
  domains:
  splits:
  construction_methods:
  label_strengths:
metrics:
  - metric_name:
    metric_type:
    value:
    threshold:
    gate_status:
    owner_layer:
failure_slices:
  - failure_tag:
    count:
    owner_layer:
    fix_route:
claim_boundary:
  allowed_claims:
  disallowed_claims:
source_paths:
  manifest:
  cases:
  predictions:
  traces:
  scores:
```

## Existing Asset Mapping

| Existing asset family | Contract mapping |
| --- | --- |
| `domain_router_eval_v1` | E1 router case label; legacy until rebuilt for aligned domains |
| `doc2dial_gold_retrieval_validation_*` | E2 strict retrieval label; `dataset_native_gold`; `doc_id + span_ids overlap` |
| `retrieval_*` and `rerank_*` curated evals | E2/E3 diagnostic labels; track depends on config/corpus manifest |
| `studentaid_heldout_eval_*` | E4 generation labels; single-domain generation evidence |
| `preference_eval_v1` and DPO reports | E4 preference labels; not retrieval-hit metrics |
| `tool_decision_*` | E5 tool-policy labels |
| `multiagent_review_*` | E6 review-loop labels |
| `agent_dialogue_*` | E7 E2E labels; legacy until aligned cases exist |
| safety/adversarial future sets | E8 labels |

## Hard Rules

- Do not mix legacy and aligned results in one scorecard namespace.
- Do not promote `smoke_only` or `stub_only` results into formal scorecard metrics.
- Do not score generation using retrieval hit metrics.
- Do not score retrieval using answer quality metrics.
- Do not use `id_sp` alone as a Doc2Dial hit.
- Do not let heldout/hidden failures enter training directly.
- Do not require old runner migration before this contract can guide G04 thin-slice mapping.

