# LangChain Local-Model Full Eval 2026-05-05

## 1. Purpose

This report verifies that the LangChain backend can run the full 10-case `agent_dialogue_eval_v1` path with `response-mode local-model`.

This extends the earlier single-chat smoke report:

- `reports/langchain_local_model_smoke_2026-05-05.md`

## 2. Command

```powershell
C:\Users\haolin6\anaconda3\envs\minimind\python.exe -m src.runtime.cli eval-agent --agent-backend langchain --response-mode local-model --embedding-backend tfidf --output-path reports/agent_dialogue_eval_v1_langchain_local_model_predictions.jsonl --metrics-out reports/agent_dialogue_eval_v1_langchain_local_model_report.csv --details-out reports/agent_dialogue_eval_v1_langchain_local_model_details.jsonl
```

## 3. Result

Status: `PASS`

| Metric | Value |
| --- | --- |
| `case_count` | `10.0000` |
| `domain_accuracy` | `1.0000` |
| `grounded_answer_rate` | `1.0000` |
| `citation_support_rate` | `1.0000` |
| `clarification_accuracy` | `1.0000` |
| `final_task_success_rate` | `1.0000` |

Artifacts:

- `reports/agent_dialogue_eval_v1_langchain_local_model_predictions.jsonl`
- `reports/agent_dialogue_eval_v1_langchain_local_model_report.csv`
- `reports/agent_dialogue_eval_v1_langchain_local_model_details.jsonl`

## 4. Additional Checks

Checked prediction output for:

- `default_policy_retrieval`
- `generic_policy_question`
- `NoneType`
- `Traceback`
- `ERROR`
- empty answer payloads

Result: no matches found.

Runtime notes:

- Model checkpoint shards loaded successfully.
- `torch` emitted a `pynvml` deprecation warning.
- Transformers emitted a `torch_dtype` deprecation warning.
- Generation emitted a warning about `top_k`; it did not fail the eval.

## 5. Claim Boundary

Verified:

- `langchain + local-model` can run the full 10-case teaching eval.
- Router, retrieval, citations, clarification, and final success fields all satisfy the current eval runner.
- The prior Unicode output issue and local-model lazy-loading issue are fixed for this path.

Not verified:

- Large-scale local-model quality.
- Human review of every generated answer.
- Production serving performance or latency.
- Clean-room local-model / CUDA install.
