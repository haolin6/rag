# LlamaFactory Clean-Room Training Preflight

Generated date: 2026-05-06
Python: `C:\Users\haolin6\Desktop\new project\.venv_full_ml_cleanroom\Scripts\python.exe`
Readiness: `structural_assets_ready_but_environment_spec_mismatch`
End-to-end training status: `not_run_heavy_boundary`

## Summary

| Check | Value |
| --- | --- |
| `llamafactory_root_exists` | `True` |
| `requires_python` | `>=3.11.0` |
| `python_satisfies_requires_python` | `False` |
| `core_training_dependencies_ok` | `False` |
| `asset_checks_ok` | `True` |
| `import_check_passed` | `True` |

## Core Training Dependency Checks

| Package | Specifier | Installed | Satisfies |
| --- | --- | --- | --- |
| `torch` | `>=2.4.0` | `2.10.0+cu130` | `True` |
| `transformers` | `!=4.52.0,!=4.57.0,<=5.2.0,>=4.55.0` | `4.57.1` | `True` |
| `datasets` | `<=4.0.0,>=2.16.0` | `3.6.0` | `True` |
| `accelerate` | `<=1.11.0,>=1.3.0` | `1.12.0` | `False` |
| `peft` | `<=0.18.1,>=0.18.0` | `0.7.1` | `False` |
| `trl` | `<=0.24.0,>=0.18.0` | `0.13.0` | `False` |
| `numpy` | `` | `1.26.4` | `True` |
| `pandas` | `` | `2.3.3` | `True` |
| `scipy` | `` | `1.15.3` | `True` |
| `safetensors` | `` | `0.7.0` | `True` |
| `pyyaml` | `` | `6.0.3` | `True` |

## LlamaFactory Config Checks

| Config | Stage | Dataset | Rows | Model Exists | Adapter Exists | Output Exists |
| --- | --- | --- | --- | --- | --- | --- |
| `configs\llamafactory\qwen3_doc2dial_studentaid_lora_sft.yaml` | `sft` | `doc2dial_studentaid_messages_zh` | `160` | `True` | `True` | `True` |
| `configs\llamafactory\qwen3_doc2dial_studentaid_lora_sft_round3_boosters_v1.yaml` | `sft` | `doc2dial_studentaid_messages_zh_with_negatives_and_boosters_v1` | `208` | `True` | `True` | `True` |
| `configs\llamafactory\qwen3_doc2dial_studentaid_lora_sft_round4_boosters_v1.yaml` | `sft` | `doc2dial_studentaid_messages_zh_with_negatives_and_boosters_round4_v1` | `224` | `True` | `True` | `True` |
| `configs\llamafactory\qwen3_doc2dial_studentaid_lora_sft_smoke.yaml` | `sft` | `doc2dial_studentaid_messages_zh` | `160` | `True` | `True` | `True` |
| `configs\llamafactory\qwen3_doc2dial_studentaid_lora_sft_with_negatives_v1.yaml` | `sft` | `doc2dial_studentaid_messages_zh_with_negatives_v1` | `184` | `True` | `True` | `True` |
| `configs\llamafactory\qwen3_preference_dpo.yaml` | `dpo` | `preference_studentaid_v2_dpo_openai` | `66` | `True` | `True` | `True` |
| `configs\llamafactory\qwen3_preference_dpo_from_studentaid_round4.yaml` | `dpo` | `preference_studentaid_v2_dpo_openai` | `66` | `True` | `True` | `True` |
| `configs\llamafactory\qwen3_preference_dpo_smoke.yaml` | `dpo` | `preference_studentaid_v2_dpo_openai` | `66` | `True` | `True` | `True` |
| `configs\llamafactory\qwen3_tool_router_sft_v1.yaml` | `sft` | `tool_decision_train_v1_router_messages` | `96` | `True` | `True` | `True` |
| `configs\llamafactory\qwen3_tool_router_sft_v1_smoke.yaml` | `sft` | `tool_decision_train_v1_router_messages` | `96` | `True` | `True` | `True` |
| `configs\llamafactory\qwen3_tool_router_sft_v2.yaml` | `sft` | `tool_decision_train_v2_router_messages` | `120` | `True` | `True` | `True` |
| `configs\llamafactory\qwen3_tool_router_sft_v2_smoke.yaml` | `sft` | `tool_decision_train_v2_router_messages` | `120` | `True` | `True` | `True` |

## Import Check

- Passed: `True`
- Return code: `0`
- Elapsed seconds: `0.04`

```text
LLAMAFACTORY_IMPORT_OK
```

## Claim Boundary

Can claim:

- LlamaFactory repository, configs, datasets, model path, and historical output directories are present.
- Current Python can import `llamafactory.cli` when `repos/LlamaFactory/src` is placed on `sys.path`.
- A structured preflight report exists for training-readiness discussion.

Cannot claim:

- LlamaFactory end-to-end SFT/DPO clean-room training has completed.
- The current `.venv_full_ml_cleanroom` satisfies the upstream LlamaFactory `pyproject.toml` environment spec.
- This preflight proves GPU memory, CUDA training stability, or optimizer/runtime behavior.

Recommended next action:

- If training-level reproducibility is required, create a Python 3.11+ clean environment that satisfies LlamaFactory's upstream dependency spec, then run the smallest smoke config first.
