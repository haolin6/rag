# G04 Thin Slice Case Map V1

Date: 2026-06-15

Goal: `G04_thin_vertical_slice`

Result type: `smoke_only`

This case map is not a formal dataset. It maps four aligned runtime smoke cases into the G03 contract so the chain can be traced across E1 Router, E2 Retrieval, E4 Generation, and E7 End-to-End.

## Run Manifest

```yaml
schema_version: eval_run_manifest_v1
run_id: g04_aligned_thin_slice_smoke_2026_06_15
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
case_set_id: g04_smoke_manual_four_domain
case_source_path: docs/eval_goals/artifacts/G04_thin_slice_case_map_v1.md
split: smoke
case_count: 4
temperature: null
seed: null
result_type: smoke_only
```

## Case Map

| Envelope case id | Source | Domain | Track | Label strength | Construction | Covered layers | Expected behavior |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `g04_dmv_address_change` | Manual smoke query based on G02 DMV smoke | `dmv` | `doc2dial_aligned_runtime` | `heuristic_label` | `source_curated` | E1/E2/E4/E7 | Route to DMV, retrieve Doc2Dial DMV evidence, produce cited template answer |
| `g04_ssa_card` | Manual smoke query for SSA document guidance | `ssa` | `doc2dial_aligned_runtime` | `heuristic_label` | `source_curated` | E1/E2/E4/E7 | Route to SSA, retrieve Doc2Dial SSA evidence, produce cited template answer |
| `g04_studentaid_fafsa` | Manual smoke query for StudentAid/FAFSA guidance | `studentaid` | `doc2dial_aligned_runtime` | `heuristic_label` | `source_curated` | E1/E2/E4/E7 | Route to StudentAid, retrieve Doc2Dial StudentAid evidence, produce cited template answer |
| `g04_va_disability` | Manual smoke query for Veterans Affairs disability compensation | `va` | `doc2dial_aligned_runtime` | `heuristic_label` | `source_curated` | E1/E2/E4/E7 | Route to Veterans Affairs, retrieve Doc2Dial VA evidence, produce cited template answer |

## Layer Projections

The same four envelope cases project into each core layer:

| Layer | Projection rule | Label type | Score type |
| --- | --- | --- | --- |
| E1 Router | `expected_domain == predicted_domain` | `router_label_v1` | Diagnostic smoke |
| E2 Retrieval | `used_tool == retrieve_knowledge` and at least one Doc2Dial citation exists | `retrieval_smoke_label_v1` | Diagnostic smoke, not strict span hit |
| E4 Generation | template final answer exists and carries citations | `generation_smoke_label_v1` | Diagnostic smoke, not groundedness score |
| E7 End-to-End | router, retrieval, final response, and trace stages are present | `e2e_smoke_label_v1` | Diagnostic smoke, not user-task success benchmark |

## Important Boundary

These cases do not replace:

- `doc2dial_gold_retrieval_validation_v1.jsonl`
- formal aligned router eval
- formal aligned E2E eval
- heldout or hidden sets
- regression sets

They only prove that the G03 contract can be populated from a real aligned runtime path.

