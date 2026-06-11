# LlamaFactory Training Smoke Plan

Current status: `historical_gpu_sft_dpo_smoke_passed_cleanroom_cuda_pending`.

This plan defines the smallest safe path for training-level reproduction. It separates two claims that should not be mixed:

- Training-level evidence on the local machine.
- Clean-room or cross-machine CUDA environment reproduction.

## 1. Current Decision

Use the historical GPU environment for immediate SFT/DPO smoke evidence:

- Python: `C:\Users\haolin6\anaconda3\envs\new_project\python.exe`
- Torch: `2.10.0+cu130`
- CUDA available: `True`
- GPU: `NVIDIA GeForce RTX 5080 Laptop GPU`
- LlamaFactory import mode: source import through `repos/LlamaFactory/src`

Reason:

- Historical logs already proved prior training used `device: cuda:0`.
- The historical environment is currently CUDA-ready.
- The dedicated `llamafactory-train` environment passes import/pip checks but has CPU torch, so it is not the fastest path to restore current training evidence.

## 2. Environment Checks

Verify the selected training environment:

```powershell
C:\Users\haolin6\anaconda3\envs\minimind\python.exe scripts\verify_llamafactory_training_env.py --report-out reports\llamafactory_training_env_verify_2026-05-06.md --json-out reports\llamafactory_training_env_verify_2026-05-06.json
```

Current result:

- `status = PASS`
- `import_ok = True`
- `pip_check_ok = True`
- `source_cli_exists = True`
- `torch_cuda_available = True`
- `training_boundary = cuda_available_not_training_run`

Assess CUDA readiness:

```powershell
C:\Users\haolin6\anaconda3\envs\minimind\python.exe scripts\assess_training_cuda_readiness.py --report-out reports\llamafactory_training_cuda_readiness_2026-05-06.md --json-out reports\llamafactory_training_cuda_readiness_2026-05-06.json
```

Current result:

- `status = cuda_ready_for_smoke`
- `torch_version = 2.10.0+cu130`
- `torch_cuda_version = 13.0`
- `torch_cuda_available = True`

## 3. SFT Smoke

Run:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File scripts\run_doc2dial_smoke_sft.ps1
```

Current result:

- Status: `pass`
- Log: `reports/llamafactory_sft_smoke_2026-05-06_002025.log`
- Output dir: `saves/qwen3-4b/doc2dial-studentaid-lora-sft-smoke`
- Device evidence: `device: cuda:0`, `compute dtype: torch.bfloat16`
- Train runtime: `5.2795` seconds
- Train loss: `5.1468`
- Eval loss: `5.8964`

## 4. DPO Smoke

Run only after SFT smoke passes:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File scripts\run_preference_dpo_smoke.ps1
```

Current result:

- Status: `pass`
- Log: `reports/llamafactory_dpo_smoke_2026-05-06_002052.log`
- Output dir: `saves/qwen3-4b/preference-dpo-v2-smoke`
- Exported preference rows: `66`
- Device evidence: `device: cuda:0`, `compute dtype: torch.bfloat16`
- Train runtime: `4.5583` seconds
- Train loss: `0.7154`
- Eval loss: `0.7172`
- Eval reward accuracy: `0.5`

## 5. Dedicated Clean-Room Env Boundary

The dedicated env still exists:

- Python: `C:\Users\haolin6\anaconda3\envs\llamafactory-train\python.exe`
- Status from prior check: import and `pip check` pass
- Current blocker: `torch 2.11.0+cpu`, `torch_cuda_available = False`

Therefore:

- Do not claim `llamafactory-train` is GPU-ready.
- Do not claim cross-machine CUDA reproduction is complete.
- Keep `environment-llamafactory-train.yml` as the target manifest for a later clean-room reproduction pass.

## 6. Claim Boundary

Can say now:

- Historical GPU LlamaFactory training path is verified.
- Current SFT and DPO smoke runs completed on `cuda:0`.
- The project has fresh training-level evidence in addition to historical training reports.

Cannot say yet:

- Dedicated clean-room `llamafactory-train` CUDA reproduction is complete.
- Cross-machine conda/CUDA one-command reproduction is complete.
- Smoke metrics prove full-scale model quality.

## 7. Interview Explanation

Use this explanation if asked why the project uses the historical GPU environment:

> I separated the problem into two claims. First, can the training chain run on this machine with GPU? Yes: the historical GPU env has `torch 2.10.0+cu130`, and both SFT and DPO smoke completed on `cuda:0`. Second, can a new clean-room training env reproduce CUDA from scratch? Not yet: the dedicated env currently has CPU torch, so I keep that as a reproducibility backlog item instead of overstating it.
