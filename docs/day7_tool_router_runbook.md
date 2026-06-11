# Day7 Tool Router SFT Runbook

## Goal

Train a dedicated `tool / no-tool` LoRA router instead of assuming answer-side SFT or DPO will automatically improve routing.

## Inputs

- Base model: `C:/Users/haolin6/Desktop/new project/models/Qwen3-4B-Instruct-2507`
- Tool supervision source: `C:/Users/haolin6/Desktop/new project/data/eval/tool_decision_train_v1.jsonl`
- Router SFT messages: `C:/Users/haolin6/Desktop/new project/data/processed/sft/tool_decision_train_v1_router_messages.jsonl`
- Dataset registry: `C:/Users/haolin6/Desktop/new project/data/llamafactory/dataset_info.json`

## Configs

- Smoke config: `C:/Users/haolin6/Desktop/new project/configs/llamafactory/qwen3_tool_router_sft_v1_smoke.yaml`
- Full config: `C:/Users/haolin6/Desktop/new project/configs/llamafactory/qwen3_tool_router_sft_v1.yaml`
- Smoke config v2: `C:/Users/haolin6/Desktop/new project/configs/llamafactory/qwen3_tool_router_sft_v2_smoke.yaml`
- Full config v2: `C:/Users/haolin6/Desktop/new project/configs/llamafactory/qwen3_tool_router_sft_v2.yaml`

## Environment

Recommended environment: `new_project`

Always set:

```powershell
$env:PYTHONPATH = "C:/Users/haolin6/Desktop/new project/repos/LlamaFactory/src"
$env:HF_DATASETS_CACHE = "C:/Users/haolin6/Desktop/new project/.cache/hf_datasets"
```

## Why This Exists

- `prompt_only_base` already shows the model can do routing, but not reliably enough on clarification and no-tool boundaries.
- `round4 SFT` and `round4 + DPO` did not improve routing; they were weaker than `prompt_only_base`.
- Therefore routing is now treated as a dedicated policy-learning track.

## Training Commands

### Smoke

```powershell
$env:PYTHONPATH = "C:/Users/haolin6/Desktop/new project/repos/LlamaFactory/src"
$env:HF_DATASETS_CACHE = "C:/Users/haolin6/Desktop/new project/.cache/hf_datasets"
C:\Users\haolin6\anaconda3\envs\new_project\python.exe -m llamafactory.cli train configs/llamafactory/qwen3_tool_router_sft_v1_smoke.yaml
```

### Full

```powershell
$env:PYTHONPATH = "C:/Users/haolin6/Desktop/new project/repos/LlamaFactory/src"
$env:HF_DATASETS_CACHE = "C:/Users/haolin6/Desktop/new project/.cache/hf_datasets"
C:\Users\haolin6\anaconda3\envs\new_project\python.exe -m llamafactory.cli train configs/llamafactory/qwen3_tool_router_sft_v1.yaml
```

### v2 Smoke

```powershell
$env:PYTHONPATH = "C:/Users/haolin6/Desktop/new project/repos/LlamaFactory/src"
$env:HF_DATASETS_CACHE = "C:/Users/haolin6/Desktop/new project/.cache/hf_datasets"
C:\Users\haolin6\anaconda3\envs\new_project\python.exe -m llamafactory.cli train configs/llamafactory/qwen3_tool_router_sft_v2_smoke.yaml
```

### v2 Full

```powershell
$env:PYTHONPATH = "C:/Users/haolin6/Desktop/new project/repos/LlamaFactory/src"
$env:HF_DATASETS_CACHE = "C:/Users/haolin6/Desktop/new project/.cache/hf_datasets"
C:\Users\haolin6\anaconda3\envs\new_project\python.exe -m llamafactory.cli train configs/llamafactory/qwen3_tool_router_sft_v2.yaml
```

## Expected Outputs

- `saves/qwen3-4b/tool-router-sft-v1-smoke`
- `saves/qwen3-4b/tool-router-sft-v1`
- `saves/qwen3-4b/tool-router-sft-v2-smoke`
- `saves/qwen3-4b/tool-router-sft-v2`

## Required Evaluation After Training

Every router checkpoint must be compared against:

- `prompt_only_base`
- `rule_router_v1`
- the previous router checkpoint

Primary metrics:

- `tool_decision_accuracy`
- `tool_selection_accuracy`
- `clarification_accuracy`
- `action_accuracy`
- `unnecessary_tool_call_rate`
- `wrong_tool_rate`

For `tool_router_sft_v2`, also require:

- compare on `tool_decision_heldout_v2.jsonl`
- compare on `tool_decision_challenge_v1.jsonl`
- compare against `prompt_only_base`, `rule_router_v1`, and `tool_router_sft_v1`

## Promotion Rule

Do not consider light RL until all of the following are true:

- a supervised router baseline exists
- `action_accuracy >= 0.93`
- `clarification_accuracy >= 0.90`
- challenge routing cases still expose mostly boundary errors
- judge / human agreement for reward-style checks is at least `0.80`
