# G01 Eval Asset Inventory

Date: 2026-06-15

Goal: `G01_inventory_boundary_freeze`

This inventory is a read-only classification of the current evaluation assets. It does not create datasets, rewrite reports, or make new quality claims.

## Evidence Read

Commands used:

```powershell
Get-Content AGENTS.md
Get-Content docs\eval_goals\eval_goal_state.yaml
Get-Content docs\eval_goals\00_goal_execution_protocol.md
Get-Content docs\eval_goals\01_inventory_boundary_freeze.md
Get-ChildItem configs\runtime; Get-ChildItem configs\domains; Get-ChildItem configs\domains_doc2dial_gold
Get-Content configs\runtime\default.yaml
Get-Content configs\domains\*.yaml
Get-Content configs\domains_doc2dial_gold\*.yaml
rg --files data/eval
rg --files reports
rg --files src/eval
rg -n "domain_config_dir|high_risk_domains" configs src
Get-ChildItem data\eval -File -Filter *.jsonl | ForEach-Object { ... line count ... }
Get-ChildItem reports\experiments -Recurse -File
Get-ChildItem data\knowledge\doc2dial_gold -Recurse -File
Get-Content selected data\eval\*.jsonl -TotalCount 3-5
rg -n "doc_id|span_ids|id_sp|first_span_rank|hit_payload" src\eval\doc2dial_gold_utils.py src\eval\doc2dial_gold_retrieval_ablation_runner.py src\eval\doc2dial_gold_rerank_ablation_runner.py
```

## Domain Tracks

| Track | Domain Set | Purpose | Enters aligned main scorecard |
| --- | --- | --- | --- |
| `legacy_curated_runtime` | `studentaid / ssa / irs / medicare` | Current GitHub-safe demo runtime, routed-agent demo, existing agent/review/tool evals | No |
| `doc2dial_aligned_runtime` | `dmv / ssa / studentaid / va` | Target formal eval track for Doc2Dial gold retrieval and future aligned runtime | Yes, after G02 |
| `studentaid_single_domain_generation` | `studentaid` | SFT/DPO/generation and tool-policy training/eval track | No as four-domain scorecard; yes only as generation/tool sub-evidence with boundary |
| `doc2dial_gold_retrieval_offline` | `dmv / ssa / studentaid / va` | Strict Doc2Dial retrieval/rerank gold-span experiments | Can contribute to retrieval scorecard when manifest is explicit |

## Config Assets

| Path | Observed role | Domain set | Classification | Boundary |
| --- | --- | --- | --- | --- |
| `configs/runtime/default.yaml` | Default runtime profile | `studentaid/ssa/irs/medicare` via `domain_config_dir: configs/domains` | `legacy_curated_runtime` | Runtime-sensitive results produced with this profile are legacy unless a different profile is recorded. |
| `configs/runtime/local_full.yaml` | Local optional runtime profile | `studentaid/ssa/irs/medicare` via `domain_config_dir: configs/domains` | `legacy_curated_runtime` | Optional stack, not aligned formal baseline. |
| `configs/domains/*.yaml` | Current runtime domain configs | `studentaid/ssa/irs/medicare` | `legacy_curated_runtime` | Has routing keywords, prompts, clarification policies, and curated knowledge paths. |
| `configs/domains_doc2dial_gold/*.yaml` | Doc2Dial retrieval-eval domain configs | `dmv/ssa/studentaid/va` | `doc2dial_gold_retrieval_offline` | Has Doc2Dial gold knowledge paths but empty `system_prompt_template` and no full routing metadata; not yet complete runtime agent config. |

Runtime-related code references found by static search:

- `src/runtime/config_loader.py` resolves `domain_config_dir` from runtime profile.
- `src/runtime/engine.py` accepts `domain_config_dir`.
- `src/runtime/cli.py` carries `domain_config_dir` into runtime/eval commands.
- `src/runtime/config_loader.py` defaults grounding high-risk domains to `medicare/irs` if not specified.
- `src/runtime/retrieval_repair.py` has a default `high_risk_domains=("medicare", "irs")`.

## Eval Data Inventory

Line counts are current JSONL line counts from `data/eval`.

| Eval asset | Lines | Layer | Track tag | Runtime-sensitive | Main aligned scorecard status | Claim boundary |
| --- | ---: | --- | --- | --- | --- | --- |
| `doc2dial_gold_retrieval_validation_v1.jsonl` | 1183 | E2 Retrieval | `doc2dial_gold_retrieval_offline` | Low for offline retrieval; high if used through runtime | Eligible for retrieval scorecard after manifest | Dataset-native Doc2Dial validation gold span. |
| `doc2dial_gold_retrieval_validation_context_v1.jsonl` | 57 | E2 Retrieval / history | `doc2dial_gold_retrieval_offline` | Low for offline retrieval; high if used through runtime | Eligible as context slice after manifest | Dataset-native Doc2Dial context-dependent gold span. |
| `doc2dial_history_required_v1.jsonl` | 229 | E2 Retrieval / history dependency | `doc2dial_gold_retrieval_offline` | Offline-only | Diagnostic only until integrated into scorecard | Counterfactual bucket, not runtime default behavior. |
| `doc2dial_history_unneeded_v1.jsonl` | 289 | E2 Retrieval / history dependency | `doc2dial_gold_retrieval_offline` | Offline-only | Diagnostic only | Counterfactual bucket, not turn-order heuristic. |
| `doc2dial_history_harmful_v1.jsonl` | 316 | E2 Retrieval / history dependency | `doc2dial_gold_retrieval_offline` | Offline-only | Diagnostic only | Counterfactual bucket for harmful history. |
| `domain_router_eval_v1.jsonl` | 12 | E1 Router | `legacy_curated_runtime` | High | Must be rebuilt/remapped after G02 for aligned scorecard | Existing expected domains include current demo routing space. |
| `agent_dialogue_eval_v1.jsonl` | 10 | E7 End-to-End | `legacy_curated_runtime` | High | Not aligned main scorecard | Current routed-agent demo cases. |
| `agent_dialogue_boundary_v1.jsonl` | 14 | E7 End-to-End / boundary | `legacy_curated_runtime` | High | Not aligned main scorecard | Legacy boundary/fallback behavior. |
| `agent_dialogue_boundary_paraphrase_v1.jsonl` | 16 | E7 End-to-End / paraphrase boundary | `legacy_curated_runtime` | High | Not aligned main scorecard | Legacy boundary regression evidence only. |
| `agent_dialogue_short_query_v1.jsonl` | 8 | E7 End-to-End / short query | `legacy_curated_runtime` | High | Not aligned main scorecard | Legacy short-query behavior. |
| `agent_dialogue_local_model_quality_v1.jsonl` | 32 | E7 / local model quality | `legacy_curated_runtime` | High | Not aligned main scorecard | Optional local HF model quality slice, not default stack claim. |
| `rag_answer_level_v1.jsonl` | 12 | E4 Generation / answer-level RAG | `legacy_curated_runtime` | High | Not aligned main scorecard | Curated `irs/medicare/ssa/studentaid` answer-level eval. |
| `multiagent_review_v1.jsonl` | 6 | E6 Review Loop | `legacy_curated_runtime` | Medium/high | Not aligned main scorecard | Deterministic reviewer-agent evidence only. |
| `multiagent_review_challenge_v2.jsonl` | 6 | E6 Review Loop challenge | `legacy_curated_runtime` | Medium/high | Not aligned main scorecard | Challenge slice; not production autonomous review claim. |
| `langgraph_node_eval_v1.jsonl` | 10 | E6/E7 LangGraph node eval | `legacy_curated_runtime` | High | Not aligned main scorecard | Existing graph/node eval, not default runtime migration. |
| `claim_grounding_v1.jsonl` | 21 | E4/E6 Claim grounding | `legacy_curated_runtime` | Medium/high | Not aligned main scorecard | Grounding/repair eval; high-risk domain defaults still legacy. |
| `query_rewrite_v1.jsonl` | 10 | E2 Retrieval repair / rewrite | `legacy_curated_runtime` | Medium | Diagnostic only | Query rewrite behavior, not formal aligned baseline. |
| `retrieval_natural_question_v1.jsonl` | 12 | E2 Retrieval | `legacy_curated_runtime` | Medium/high | Not aligned main scorecard | Natural-question curated retrieval eval. |
| `retrieval_semantic_v2_eval.jsonl` | 10 | E2/E3 Retrieval/rerank | `legacy_curated_runtime` | Medium/high | Not aligned main scorecard | Curated semantic retrieval eval. |
| `studentaid_heldout_eval_v1.jsonl` | 24 | E4 Generation / SFT heldout | `studentaid_single_domain_generation` | Low for offline generation; high if runtime-coupled | Generation sub-evidence only | Single-domain heldout; do not describe as four-domain training. |
| `studentaid_heldout_eval_v2.jsonl` | 48 | E4 Generation / SFT heldout | `studentaid_single_domain_generation` | Low for offline generation; high if runtime-coupled | Generation sub-evidence only | Single-domain heldout; not retrieval-hit eval. |
| `studentaid_challenge_eval_v1.jsonl` | 24 | E4 Generation challenge | `studentaid_single_domain_generation` | Low/medium | Generation sub-evidence only | Challenge cases; not hidden benchmark. |
| `preference_eval_v1.jsonl` | 40 | E4/E5 Preference/DPO eval | `studentaid_single_domain_generation` | Low | Preference sub-evidence only | Pairwise/preference signal; not independent human review. |
| `best_of_8_diagnostic_v1.jsonl` | 12 | E4 Generation diagnostic | `studentaid_single_domain_generation` | Low | Diagnostic only | Best-of diagnostic, not formal product metric. |
| `tool_decision_eval_v1.jsonl` | 24 | E5 Tool policy | `studentaid_single_domain_generation` | Low/medium | Tool sub-evidence only | Tool/no-tool decision slice, mostly StudentAid. |
| `tool_decision_heldout_v2.jsonl` | 48 | E5 Tool policy heldout | `studentaid_single_domain_generation` | Low/medium | Tool sub-evidence only | Heldout must not be fed into training. |
| `tool_decision_challenge_v1.jsonl` | 24 | E5 Tool policy challenge | `studentaid_single_domain_generation` | Low/medium | Challenge only | Challenge cases, not hidden. |
| `tool_decision_train_v1.jsonl` | 96 | E5 Tool policy train | `studentaid_single_domain_generation` | Low | Training asset, not eval scorecard | Training split. |
| `tool_decision_train_v2.jsonl` | 120 | E5 Tool policy train | `studentaid_single_domain_generation` | Low | Training asset, not eval scorecard | Training split. |
| `eval_dialogue_v1.jsonl` | 8 | Early dialogue eval | `legacy_curated_runtime` | High | Not aligned main scorecard | Historical small eval. |

Schema files under `data/eval/*_schema.md` inherit the tag of their paired JSONL asset. `alignment_scorecard_v1_template.json` is a template, not an observed evaluation result.

## Report Classification Rules

Reports are too numerous to manually re-list one by one in this artifact. For G01, each existing report receives at least one tag by the following ordered rules. If a report matches multiple rules, the stricter boundary wins.

| Path pattern | Tag | Main aligned scorecard status | Boundary |
| --- | --- | --- | --- |
| `reports/experiments/doc2dial_gold/**` | `doc2dial_gold_retrieval_result` | Eligible for retrieval/rerank scorecard after manifest | Strict retrieval/rerank only, not answer quality. |
| `reports/experiments/history_dependency/**` | `doc2dial_history_diagnostic_result` | Diagnostic only | Offline retrieval repair/history dependency, not runtime default. |
| `reports/round4_sft*.json`, `reports/best_of8*`, `reports/preference_eval_round4_vs_dpo_metrics.json`, `reports/key_experiment_doc2dial_studentaid*`, `reports/key_experiment_preference*` | `generation_single_domain_result` | Generation/preference sub-evidence only | Studentaid-centered SFT/DPO/generation evidence. |
| `reports/tool_*`, `reports/goal_*tool*`, `reports/goal_baseline_2026_05_22/tool_decision*`, `reports/goal_final_2026_05_22/tool_decision*` | `tool_policy_result` | Tool sub-evidence only | Tool decision eval, not full runtime score. |
| `reports/domain_router*`, `reports/*router*`, `reports/goal_*router*` | `legacy_router_result` unless manifest says otherwise | Not aligned main scorecard | Uses current demo routing space unless proven otherwise. |
| `reports/agent_dialogue*`, `reports/goal_*agent*`, `reports/retrieval_*agent*`, `reports/langgraph_agent*` | `legacy_runtime_result` unless manifest says otherwise | Not aligned main scorecard | Runtime-sensitive current demo results. |
| `reports/multiagent_review*`, `reports/review_loop*`, `reports/langgraph_multiagent*`, `reports/regression_*multiagent*` | `legacy_review_loop_result` | Not aligned main scorecard | Deterministic reviewer-agent evidence only. |
| `reports/experiments/rag_answer_level*`, `reports/experiments/retrieval_natural*`, `reports/experiments/retrieval_ablation/**`, `reports/experiments/rerank_*`, `reports/rerank_ablation_clean_v2/**`, `reports/retrieval_semantic*` | `legacy_or_curated_retrieval_generation_experiment` | Not aligned unless remapped and manifest proves aligned | Curated or older RAG/retrieval experiments. |
| `reports/manual_quality_review*` | `assistant_or_manual_review_artifact` | Evidence support only | Do not claim external expert review. |
| `reports/project_verification*`, `reports/environment*`, `reports/full_ml*`, `reports/llamafactory*`, `reports/interview*`, `reports/submission_screenshots/**` | `reproducibility_or_demo_artifact` | Not scorecard metric | Useful for environment/demo claims, not quality benchmark. |
| Any other `reports/**` | `unknown_until_verified` | Excluded until inspected | Cannot enter scorecard without manifest/source boundary. |

## Runtime-Sensitive Results That Must Be Re-run After G02

The following families depend on runtime domain set, router label space, domain config, corpus/index paths, or review risk settings. They cannot be treated as aligned formal results until `G02_runtime_alignment_gate` completes and they are re-run or remapped with an aligned manifest:

- Router eval reports.
- Agent dialogue / E2E reports.
- RAG answer-level runtime reports.
- Review-loop reports when cases or risk domains are `irs/medicare`.
- LangGraph node/agent reports that run through current runtime.
- Retrieval/rerank reports that use `configs/domains` or curated knowledge paths rather than `configs/domains_doc2dial_gold`.

## Static Assets Not Invalidated By Runtime Alignment

These can be retained as design/contract evidence even if runtime domains change:

- Main spec and goal execution protocol.
- Eval layer matrix and schema design.
- Dataset construction protocol.
- Split/family-level contamination policy.
- Badcase lifecycle design.
- Doc2Dial gold retrieval cases and corpus snapshots, provided the strict hit definition is preserved.

## Claim Boundaries

- Current default runtime demo remains `studentaid/ssa/irs/medicare`.
- Target formal aligned eval should use `dmv/ssa/studentaid/va` after G02.
- `irs/medicare` are curated/source-check demo domains, not Doc2Dial gold domains.
- Generation SFT/DPO evidence is `studentaid`-centered and answer/preference-level.
- Retrieval gold evidence is Doc2Dial span-labeled and must be scored as retrieval/rerank, not generation.
- A strict Doc2Dial retrieval hit requires matching `doc_id` plus overlapping `span_ids`.

