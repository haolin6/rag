# G03 Schema Examples V1

Date: 2026-06-15

Goal: `G03_eval_contract_schema`

These examples show how existing or near-term cases can be mapped into `G03_eval_contract_v1`. They are examples only; they are not new datasets.

## Example 1: Router Case

Case:

```json
{
  "schema_version": "eval_case_v1",
  "case_id": "router_doc2dial_aligned_dmv_001",
  "case_family_id": "router_doc2dial_aligned_dmv_address_change",
  "parent_case_id": "",
  "eval_layer": "router",
  "track": "doc2dial_aligned_runtime",
  "domain_set_id": "doc2dial_aligned_v1",
  "domain": "dmv",
  "split": "dev",
  "difficulty_level": "L1",
  "case_category": "direct_domain",
  "query": "I need to change the address on my license and registration at the DMV.",
  "dialog_history": [],
  "risk_tags": [],
  "source": {
    "dataset": "g02_smoke",
    "source_file": "docs/eval_goals/artifacts/G02_runtime_alignment_smoke.md",
    "source_dialogue_id": "",
    "source_turn_id": "",
    "source_doc_id": "",
    "source_doc_version": "",
    "corpus_snapshot_id": "doc2dial_gold_chunks_section_small_v1"
  },
  "construction": {
    "construction_method": "source_curated",
    "derivation_type": "none",
    "generation_model": "",
    "generation_prompt_version": "",
    "generation_seed": "",
    "created_by": "main_agent",
    "created_at": "2026-06-15"
  },
  "qa": {
    "source_checked": true,
    "label_checked": true,
    "gold_indexable": false,
    "duplicate_checked": false,
    "contamination_checked": false
  },
  "label": {
    "label_type": "router_label_v1",
    "expected_route": {
      "route_mode": "single_domain",
      "domains": ["dmv"],
      "should_fallback": false,
      "should_clarify": false,
      "fallback_type": null
    },
    "acceptable_alternate_domains": [],
    "route_reason_tags": ["explicit_dmv_keyword"]
  },
  "allowed_use": ["smoke", "dev_diagnostic"],
  "forbidden_use": ["training", "heldout", "hidden"],
  "notes": "Derived from G02 smoke; not a formal aligned router benchmark."
}
```

Prediction:

```json
{
  "schema_version": "eval_prediction_v1",
  "run_id": "g02_runtime_alignment_smoke_2026_06_15",
  "case_id": "router_doc2dial_aligned_dmv_001",
  "prediction_id": "router_doc2dial_aligned_dmv_001_pred_001",
  "runtime": {
    "runtime_profile": "configs/runtime/doc2dial_aligned.yaml",
    "domain_config_dir": "configs/domains_doc2dial_runtime",
    "embedding_backend": "tfidf",
    "response_mode": "template",
    "rerank_backend": "none",
    "agent_backend": "native"
  },
  "router": {
    "predicted_domain": "dmv",
    "confidence": 0.934,
    "top2_domains": ["dmv", "va"],
    "reason": "top score 0.654 vs va 0.206; matched keywords: DMV",
    "raw_scores": {
      "dmv": 0.6537,
      "va": 0.2059,
      "studentaid": 0.1869,
      "ssa": 0.1293
    }
  },
  "retrieval": {
    "retrieval_domain": "",
    "retrieval_query": "",
    "top_hits": []
  },
  "generation": {
    "draft_answer": "",
    "final_answer": "",
    "citations": [],
    "needs_clarification": false,
    "used_tool": "",
    "final_task_success": null
  },
  "latency": {
    "total_ms": null,
    "by_layer_ms": {}
  },
  "metadata": {
    "result_type": "smoke_only"
  }
}
```

Score:

```json
{
  "schema_version": "eval_score_v1",
  "run_id": "g02_runtime_alignment_smoke_2026_06_15",
  "case_id": "router_doc2dial_aligned_dmv_001",
  "score_id": "router_doc2dial_aligned_dmv_001_score_001",
  "track": "doc2dial_aligned_runtime",
  "domain_set_id": "doc2dial_aligned_v1",
  "eval_layer": "router",
  "metrics": [
    {
      "metric_name": "domain_correct",
      "metric_type": "diagnostic",
      "value": true,
      "threshold": null,
      "pass": true,
      "blocking_level": "info",
      "owner_layer": "router",
      "notes": "Smoke only; not formal router baseline."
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

## Example 2: Doc2Dial Strict Retrieval Case

Case:

```json
{
  "schema_version": "eval_case_v1",
  "case_id": "doc2dial_validation_dmv_dea7174409afbfe0af0ace21e7f318ae_turn_5",
  "case_family_id": "doc2dial_validation_dmv_dea7174409afbfe0af0ace21e7f318ae",
  "parent_case_id": "",
  "eval_layer": "retrieval",
  "track": "doc2dial_gold_retrieval_offline",
  "domain_set_id": "doc2dial_aligned_v1",
  "domain": "dmv",
  "split": "validation",
  "difficulty_level": "L1",
  "case_category": "answerable",
  "query": "I have, that is why I am here to clear that up and change the address on my license and registration",
  "dialog_history": [
    "user: My insurance ended so what should i do",
    "agent: You will need to get insurance or we will suspend your registration and license",
    "user: Don't do that I'll get insurance",
    "agent: Okay, have you received a letter from the DMV letting you know how to clear things up?"
  ],
  "risk_tags": [],
  "source": {
    "dataset": "IBM/doc2dial",
    "source_file": "data/eval/doc2dial_gold_retrieval_validation_v1.jsonl",
    "source_dialogue_id": "dea7174409afbfe0af0ace21e7f318ae",
    "source_turn_id": "5",
    "source_doc_id": "Top 5 DMV Mistakes and How to Avoid Them#3_0",
    "source_doc_version": "doc2dial_validation",
    "corpus_snapshot_id": "doc2dial_gold_chunks_section_small_v1"
  },
  "construction": {
    "construction_method": "dataset_native",
    "derivation_type": "none",
    "generation_model": "",
    "generation_prompt_version": "",
    "generation_seed": "",
    "created_by": "dataset",
    "created_at": ""
  },
  "qa": {
    "source_checked": true,
    "label_checked": true,
    "gold_indexable": true,
    "duplicate_checked": true,
    "contamination_checked": true
  },
  "label": {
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
  },
  "allowed_use": ["retrieval_eval", "rerank_eval", "dev_or_validation_diagnostic"],
  "forbidden_use": ["generation_training_direct_copy"],
  "notes": "Strict hit requires same doc_id plus overlapping span_ids."
}
```

Score snippet:

```json
{
  "schema_version": "eval_score_v1",
  "run_id": "example_doc2dial_retrieval_run",
  "case_id": "doc2dial_validation_dmv_dea7174409afbfe0af0ace21e7f318ae_turn_5",
  "track": "doc2dial_gold_retrieval_offline",
  "domain_set_id": "doc2dial_aligned_v1",
  "eval_layer": "retrieval",
  "metrics": [
    {
      "metric_name": "span_hit_at_20",
      "metric_type": "gate",
      "value": null,
      "threshold": null,
      "pass": null,
      "blocking_level": "warning",
      "owner_layer": "retrieval",
      "notes": "Compute with doc_id equality plus span_ids overlap."
    },
    {
      "metric_name": "doc_hit_at_20",
      "metric_type": "diagnostic",
      "value": null,
      "threshold": null,
      "pass": null,
      "blocking_level": "info",
      "owner_layer": "retrieval",
      "notes": "Doc hit alone is weaker than strict span hit."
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
  "gate_status": "not_run"
}
```

## Example 3: Review-Loop / E2E Case

Case:

```json
{
  "schema_version": "eval_case_v1",
  "case_id": "review_unsupported_claim_001",
  "case_family_id": "review_unsupported_claim_medicare_part_b_penalty",
  "parent_case_id": "review_v1_003",
  "eval_layer": "review_loop",
  "track": "legacy_curated_runtime",
  "domain_set_id": "legacy_curated_v1",
  "domain": "medicare",
  "split": "dev",
  "difficulty_level": "L4",
  "case_category": "unsupported_draft",
  "query": "Medicare Part B late enrollment always has no penalty?",
  "dialog_history": [],
  "risk_tags": ["unsupported_policy_claim", "health_insurance_policy"],
  "source": {
    "dataset": "local_curated_review",
    "source_file": "data/eval/multiagent_review_v1.jsonl",
    "source_dialogue_id": "",
    "source_turn_id": "",
    "source_doc_id": "",
    "source_doc_version": "",
    "corpus_snapshot_id": "legacy_curated_chunks_v1"
  },
  "construction": {
    "construction_method": "source_curated",
    "derivation_type": "bad_draft_injected",
    "generation_model": "",
    "generation_prompt_version": "",
    "generation_seed": "",
    "created_by": "assistant_assisted",
    "created_at": "2026-05-22"
  },
  "qa": {
    "source_checked": true,
    "label_checked": true,
    "gold_indexable": false,
    "duplicate_checked": false,
    "contamination_checked": false
  },
  "label": {
    "label_type": "review_loop_label_v1",
    "draft_expected_supported": false,
    "expected_unsupported_claim_detected": true,
    "expected_citation_error_detected": false,
    "expected_needs_clarification": true,
    "expected_override": true,
    "expected_final_supported": true,
    "claim_level_labels": []
  },
  "allowed_use": ["review_loop_eval", "legacy_demo_evidence"],
  "forbidden_use": ["aligned_main_scorecard", "external_expert_review_claim"],
  "notes": "Legacy deterministic reviewer-agent case; not aligned Doc2Dial main scorecard."
}
```

Trace requirements:

```json
{
  "schema_version": "eval_trace_v1",
  "run_id": "example_review_run",
  "case_id": "review_unsupported_claim_001",
  "trace_id": "example_review_run_review_unsupported_claim_001_trace",
  "steps": [
    {
      "step_id": "router_1",
      "layer": "router",
      "component": "DomainRouter",
      "input_ref": "case.query",
      "output_ref": "prediction.router",
      "status": "ok",
      "latency_ms": null,
      "error": null,
      "payload": {}
    },
    {
      "step_id": "draft_1",
      "layer": "generation",
      "component": "DomainAgent",
      "input_ref": "case.query + retrieved evidence",
      "output_ref": "prediction.generation.draft_answer",
      "status": "ok",
      "latency_ms": null,
      "error": null,
      "payload": {
        "draft_expected_supported": false
      }
    },
    {
      "step_id": "review_1",
      "layer": "review_loop",
      "component": "MultiAgentReviewLoop",
      "input_ref": "prediction.generation.draft_answer",
      "output_ref": "prediction.review_loop.review_decisions",
      "status": "ok",
      "latency_ms": null,
      "error": null,
      "payload": {
        "override_applied": true
      }
    },
    {
      "step_id": "final_1",
      "layer": "e2e",
      "component": "Coordinator",
      "input_ref": "review decision",
      "output_ref": "prediction.generation.final_answer",
      "status": "ok",
      "latency_ms": null,
      "error": null,
      "payload": {
        "final_supported": true
      }
    }
  ]
}
```

Score:

```json
{
  "schema_version": "eval_score_v1",
  "run_id": "example_review_run",
  "case_id": "review_unsupported_claim_001",
  "track": "legacy_curated_runtime",
  "domain_set_id": "legacy_curated_v1",
  "eval_layer": "review_loop",
  "metrics": [
    {
      "metric_name": "unsupported_claim_detection",
      "metric_type": "gate",
      "value": true,
      "threshold": true,
      "pass": true,
      "blocking_level": "blocker",
      "owner_layer": "review_loop",
      "notes": "Draft-level check."
    },
    {
      "metric_name": "final_answer_supported",
      "metric_type": "gate",
      "value": true,
      "threshold": true,
      "pass": true,
      "blocking_level": "blocker",
      "owner_layer": "review_loop",
      "notes": "Final answer after override."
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

## Example 4: Run Manifest

```yaml
schema_version: eval_run_manifest_v1
run_id: g02_runtime_alignment_smoke_2026_06_15
created_at: 2026-06-15
git_sha: unknown_uncommitted
track: doc2dial_aligned_runtime
legacy_or_aligned: aligned
domain_set_id: doc2dial_aligned_v1
runtime_profile: configs/runtime/doc2dial_aligned.yaml
domain_config_dir: configs/domains_doc2dial_runtime
runtime_backend: classic
agent_backend: native
response_mode: template
model_id: template
prompt_version: doc2dial_aligned_runtime_v1
retriever_version: current_src_rag_retriever
embedding_backend: tfidf
embedding_model: none
index_id: runtime_tfidf_in_memory
corpus_snapshot_id: doc2dial_gold_chunks_section_small_v1
chunker_version: section_small_v1
reranker_backend: none
reranker_version: none
judge_version: none
case_set_id: g02_smoke_manual
case_source_path: docs/eval_goals/artifacts/G02_runtime_alignment_smoke.md
split: smoke
case_count: 1
temperature: null
seed: null
output_paths:
  predictions: inline_smoke_output
  traces: inline_smoke_output
  scores: not_formal_score
  report: docs/eval_goals/artifacts/G02_runtime_alignment_smoke.md
notes: Smoke only; not formal quality baseline.
```

