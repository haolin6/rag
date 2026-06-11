# LangChain + Local-Model Quality Eval v1 2026-05-05

## 1. Purpose

This report closes the gap that the previous `langchain + local-model` evidence only covered a 10-case teaching eval.

The new validation expands coverage to 32 cases and adds a second-pass quality audit for generated answers.

## 2. Scope

Evaluation set:

- `data/eval/agent_dialogue_local_model_quality_v1.jsonl`
- 32 cases total
- 23 answerable cases
- 9 fallback / clarification cases

Case composition:

- 10 original teaching cases from `agent_dialogue_eval_v1`
- 14 boundary cases from `agent_dialogue_boundary_v1`
- 8 natural-language paraphrase cases

Runtime:

- Python: `.venv_full_ml_cleanroom\Scripts\python.exe`
- Agent backend: `langchain`
- Response mode: `local-model`
- Embedding backend: `tfidf`
- Model path: `models/Qwen3-4B-Instruct-2507`

## 3. Code Fixes From This Eval

The first audit exposed two quality issues that ordinary `eval-agent` metrics did not catch:

1. LangChain `HumanMessage` was passed to the local model with role `human`, while the local Qwen chat template expects `user`.
2. Many generated answers had citations attached in `AgentResponse.citations`, but the answer text itself did not consistently include `[1]` style citation markers.

Fixes:

- `src/agents/langchain_backend.py` now maps `human -> user` and `ai -> assistant` before calling the local model.
- `src/agents/generators.py` now gives stricter direct-answer instructions and appends inline citation markers when the model omits them.
- `src/eval/local_model_quality_audit.py` now checks prompt leakage, internal label leakage, fallback safety, citation markers, and evidence-keyword relevance.

## 4. Commands

Template preflight:

```powershell
.venv_full_ml_cleanroom\Scripts\python.exe -m src.runtime.cli eval-agent --agent-backend langchain --embedding-backend tfidf --cases data\eval\agent_dialogue_local_model_quality_v1.jsonl --output-path reports\agent_dialogue_local_model_quality_v1_template_predictions.jsonl --metrics-out reports\agent_dialogue_local_model_quality_v1_template_report.csv --details-out reports\agent_dialogue_local_model_quality_v1_template_details.jsonl
```

Local-model eval:

```powershell
.venv_full_ml_cleanroom\Scripts\python.exe -m src.runtime.cli eval-agent --agent-backend langchain --response-mode local-model --embedding-backend tfidf --cases data\eval\agent_dialogue_local_model_quality_v1.jsonl --output-path reports\agent_dialogue_local_model_quality_v1_langchain_local_model_predictions.jsonl --metrics-out reports\agent_dialogue_local_model_quality_v1_langchain_local_model_report.csv --details-out reports\agent_dialogue_local_model_quality_v1_langchain_local_model_details.jsonl
```

Quality audit:

```powershell
.venv_full_ml_cleanroom\Scripts\python.exe -m src.eval.local_model_quality_audit --cases data\eval\agent_dialogue_local_model_quality_v1.jsonl --predictions reports\agent_dialogue_local_model_quality_v1_langchain_local_model_predictions.jsonl --metrics-out reports\agent_dialogue_local_model_quality_v1_quality_audit_report.csv --details-out reports\agent_dialogue_local_model_quality_v1_quality_audit_details.jsonl
```

## 5. End-to-End Metrics

Source: `reports/agent_dialogue_local_model_quality_v1_langchain_local_model_report.csv`

| Metric | Value |
| --- | --- |
| `case_count` | `32.0000` |
| `domain_accuracy` | `1.0000` |
| `grounded_answer_rate` | `1.0000` |
| `citation_support_rate` | `1.0000` |
| `clarification_accuracy` | `1.0000` |
| `final_task_success_rate` | `1.0000` |

## 6. Quality Audit Metrics

Source: `reports/agent_dialogue_local_model_quality_v1_quality_audit_report.csv`

| Metric | Value |
| --- | --- |
| `case_count` | `32.0000` |
| `answerable_case_count` | `23.0000` |
| `fallback_case_count` | `9.0000` |
| `non_empty_answer_rate` | `1.0000` |
| `cjk_answer_rate` | `1.0000` |
| `prompt_leak_free_rate` | `1.0000` |
| `internal_label_leak_free_rate` | `1.0000` |
| `answerable_has_citations_rate` | `1.0000` |
| `answerable_has_citation_marker_rate` | `1.0000` |
| `expected_sources_supported_rate` | `1.0000` |
| `fallback_safe_rate` | `1.0000` |
| `answerable_not_over_refusal_rate` | `1.0000` |
| `answer_relevant_to_evidence_rate` | `1.0000` |
| `length_ok_rate` | `1.0000` |
| `quality_gate_pass` | `1.0000` |

## 7. Before / After Self-Correction

Before the role-mapping and citation-marker fixes:

- `answerable_has_citation_marker_rate = 0.2812`
- After adding relevance audit, old predictions had `answer_relevant_to_evidence_rate = 0.3750`
- `quality_gate_pass = 0.0000`

After the fixes:

- `answerable_has_citation_marker_rate = 1.0000`
- `answer_relevant_to_evidence_rate = 1.0000`
- `quality_gate_pass = 1.0000`

This is an important interview point: the initial green `eval-agent` score was not sufficient, and a stricter audit exposed real output-quality issues.

## 8. Claim Boundary

Verified:

- `langchain + local-model` can run a 32-case mixed eval in the full ML clean-room venv.
- Local-model outputs are non-empty, Chinese, citation-attached, inline-cited, prompt-leak-free, internal-label-leak-free, fallback-safe, and relevant to attached evidence by the current automated audit.
- The local Qwen path works with the custom router and LangChain prompt/retriever layer.

Not verified:

- Human preference quality at scale.
- Production-grade answer quality across complete policy corpora.
- Robustness to arbitrary natural-language paraphrases outside this 32-case set.
- LlamaFactory end-to-end training inside the clean-room venv.

## 9. Interview Takeaway

The strongest way to explain this iteration:

> I did not treat a green route/citation metric as enough. I added a local-model quality audit, found that the generated answers were sometimes generic despite passing structural metrics, fixed the LangChain role mapping and citation-marker behavior, then reran the 32-case eval until both structural and output-quality gates passed.
