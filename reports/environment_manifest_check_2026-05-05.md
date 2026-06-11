# Environment Manifest Check 2026-05-05

## 1. Purpose

This report verifies that the new root-level `requirements.txt` matches the current working environment closely enough to support the documented routed-agent smoke path.

It does not claim clean-room installation has been completed.

## 2. Environment

- Workspace: `C:\Users\haolin6\Desktop\new project`
- Python executable: `C:\Users\haolin6\anaconda3\envs\minimind\python.exe`
- Python version: `3.10.19`
- Manifest: `requirements.txt`

## 3. Import Check

Command:

```powershell
C:\Users\haolin6\anaconda3\envs\minimind\python.exe -c "import sys, torch, transformers, peft, sentence_transformers, sklearn, yaml, langchain, langchain_core, datasets, huggingface_hub, numpy; print('IMPORT_OK'); ..."
```

Result: `PASS`

Observed package versions:

| Package | Version |
| --- | --- |
| `python` | `3.10.19` |
| `torch` | `2.10.0+cu130` |
| `transformers` | `4.57.1` |
| `peft` | `0.7.1` |
| `sentence_transformers` | `2.3.1` |
| `scikit_learn` | `1.5.1` |
| `pyyaml` | `6.0.3` |
| `langchain` | `1.2.17` |
| `langchain_core` | `1.3.2` |
| `datasets` | `3.6.0` |
| `huggingface_hub` | `0.36.2` |
| `numpy` | `1.26.4` |

Runtime note:

- `torch` emitted a `pynvml` deprecation warning during import. This did not fail the import or smoke tests.

## 4. Routed-Agent Router Smoke

Command:

```powershell
C:\Users\haolin6\anaconda3\envs\minimind\python.exe -m src.runtime.cli eval-router --embedding-backend tfidf --output-path reports/iter02_router_predictions.jsonl --metrics-out reports/iter02_router_report.csv --details-out reports/iter02_router_details.jsonl
```

Result: `PASS`

Metrics:

| Metric | Value |
| --- | --- |
| `case_count` | `12.0000` |
| `domain_accuracy` | `1.0000` |
| `top2_recall` | `1.0000` |
| `low_confidence_abstain_rate` | `1.0000` |
| `cross_domain_misroute_rate` | `0.0000` |

Artifacts:

- `reports/iter02_router_predictions.jsonl`
- `reports/iter02_router_report.csv`
- `reports/iter02_router_details.jsonl`

## 5. LangChain Agent Smoke

Command:

```powershell
C:\Users\haolin6\anaconda3\envs\minimind\python.exe -m src.runtime.cli eval-agent --agent-backend langchain --embedding-backend tfidf --output-path reports/iter02_agent_langchain_predictions.jsonl --metrics-out reports/iter02_agent_langchain_report.csv --details-out reports/iter02_agent_langchain_details.jsonl
```

Result: `PASS`

Metrics:

| Metric | Value |
| --- | --- |
| `case_count` | `10.0000` |
| `domain_accuracy` | `1.0000` |
| `grounded_answer_rate` | `1.0000` |
| `citation_support_rate` | `1.0000` |
| `clarification_accuracy` | `1.0000` |
| `final_task_success_rate` | `1.0000` |

Artifacts:

- `reports/iter02_agent_langchain_predictions.jsonl`
- `reports/iter02_agent_langchain_report.csv`
- `reports/iter02_agent_langchain_details.jsonl`

## 6. Claim Boundary

Verified:

- The current `minimind` environment can import the packages listed in the manifest.
- The routed-agent router smoke path runs with `tfidf`.
- The LangChain agent backend runs with `response-mode template` and `tfidf`.

Not verified:

- A fresh environment can install `requirements.txt` from scratch.
- CUDA driver compatibility on another machine.
- Full LlamaFactory training environment reproducibility.

Follow-up:

- `langchain + local-model` single-chat smoke was verified later in `reports/langchain_local_model_smoke_2026-05-05.md`.
- Full local-model eval quality remains unverified.
