# Clean-Room Runtime Install 2026-05-05

## 1. Purpose

This report verifies that the four-domain routed-agent runtime can be installed and executed in a clean project-local virtual environment.

This is a runtime verification, not a full training-stack verification.

## 2. Scope

Verified manifest:

- `requirements-runtime.txt`

Clean environment:

- `.venv_cleanroom_runtime`
- Python version: `3.10.19`
- Created under workspace: `C:\Users\haolin6\Desktop\new project`

Why this uses `requirements-runtime.txt` instead of root `requirements.txt`:

- `requirements-runtime.txt` covers template-mode routed-agent runtime, `tfidf` retrieval, and `native / langchain` backends.
- Root `requirements.txt` includes CUDA PyTorch, Transformers, PEFT, TRL, datasets, and local-model/training dependencies.
- The full ML stack remains documented, but it is heavier and hardware-specific; it was not clean-room installed in this iteration.

## 3. Environment Creation Notes

Initial `venv` creation hit an `ensurepip` temp-file permission issue.

Working approach:

```powershell
C:\Users\haolin6\anaconda3\envs\minimind\python.exe -m venv .venv_cleanroom_runtime
C:\Users\haolin6\anaconda3\envs\minimind\python.exe -m pip --python .venv_cleanroom_runtime\Scripts\python.exe install -r requirements-runtime.txt
```

The first install attempt failed under sandboxed network restrictions. It succeeded after approved network escalation.

## 4. Import Check

Command:

```powershell
.venv_cleanroom_runtime\Scripts\python.exe -c "import sklearn, yaml, langchain, langchain_core, numpy, scipy; import src.runtime.cli; print('CLEAN_RUNTIME_IMPORT_OK')"
```

Result: `PASS`

Observed versions:

| Package | Version |
| --- | --- |
| `scikit-learn` | `1.5.1` |
| `PyYAML` | `6.0.3` |
| `langchain` | `1.2.17` |
| `langchain-core` | `1.3.2` |
| `numpy` | `1.26.4` |
| `scipy` | `1.15.3` |

## 5. Router Smoke

Command:

```powershell
.venv_cleanroom_runtime\Scripts\python.exe -m src.runtime.cli eval-router --embedding-backend tfidf --output-path reports/iter05_clean_router_predictions.jsonl --metrics-out reports/iter05_clean_router_report.csv --details-out reports/iter05_clean_router_details.jsonl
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

- `reports/iter05_clean_router_predictions.jsonl`
- `reports/iter05_clean_router_report.csv`
- `reports/iter05_clean_router_details.jsonl`

## 6. LangChain Agent Smoke

Command:

```powershell
.venv_cleanroom_runtime\Scripts\python.exe -m src.runtime.cli eval-agent --agent-backend langchain --embedding-backend tfidf --output-path reports/iter05_clean_agent_langchain_predictions.jsonl --metrics-out reports/iter05_clean_agent_langchain_report.csv --details-out reports/iter05_clean_agent_langchain_details.jsonl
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

- `reports/iter05_clean_agent_langchain_predictions.jsonl`
- `reports/iter05_clean_agent_langchain_report.csv`
- `reports/iter05_clean_agent_langchain_details.jsonl`

## 7. Claim Boundary

Verified:

- A clean project-local runtime environment can install `requirements-runtime.txt`.
- The clean runtime environment can run routed-agent router evaluation.
- The clean runtime environment can run LangChain backend agent evaluation in template mode.

Not verified:

- Full root `requirements.txt` clean-room install.
- CUDA PyTorch installation in a fresh environment.
- Local-model generation in the clean runtime environment.
- Full LlamaFactory training environment reproducibility.
