# LlamaFactory Historical GPU Smoke Evidence

Generated date: 2026-05-06

Status: `pass`

## What Changed

The training smoke path was switched from the dedicated `llamafactory-train` environment back to the historical GPU environment:

- Selected Python: `C:\Users\haolin6\anaconda3\envs\new_project\python.exe`
- Torch stack: `torch 2.10.0+cu130`
- GPU: `NVIDIA GeForce RTX 5080 Laptop GPU`
- LlamaFactory import mode: source import through `repos/LlamaFactory/src`

This resolves the immediate training-evidence gap without waiting on another large CUDA wheel install.

## Environment Evidence

| Item | Value |
| --- | --- |
| Environment report | `reports/llamafactory_training_env_verify_2026-05-06.md` |
| CUDA readiness report | `reports/llamafactory_training_cuda_readiness_2026-05-06.md` |
| Environment verification status | `PASS` |
| CUDA readiness status | `cuda_ready_for_smoke` |
| Torch version | `2.10.0+cu130` |
| Torch CUDA available | `True` |
| Torch CUDA version | `13.0` |

## SFT Smoke

Command:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File scripts\run_doc2dial_smoke_sft.ps1
```

Evidence:

| Item | Value |
| --- | --- |
| Status | `pass` |
| Log | `reports/llamafactory_sft_smoke_2026-05-06_002025.log` |
| Output dir | `saves/qwen3-4b/doc2dial-studentaid-lora-sft-smoke` |
| Device evidence | `device: cuda:0`, `compute dtype: torch.bfloat16` |
| Train runtime | `5.2795` seconds |
| Train samples/s | `2.652` |
| Train steps/s | `0.379` |
| Train loss | `5.1468` |
| Eval loss | `5.8964` |

## DPO Smoke

Command:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File scripts\run_preference_dpo_smoke.ps1
```

Evidence:

| Item | Value |
| --- | --- |
| Status | `pass` |
| Log | `reports/llamafactory_dpo_smoke_2026-05-06_002052.log` |
| Output dir | `saves/qwen3-4b/preference-dpo-v2-smoke` |
| Exported preference rows | `66` |
| Device evidence | `device: cuda:0`, `compute dtype: torch.bfloat16` |
| Train runtime | `4.5583` seconds |
| Train samples/s | `2.194` |
| Train steps/s | `0.658` |
| Train loss | `0.7154` |
| Eval loss | `0.7172` |
| Eval reward accuracy | `0.5` |

## Claim Boundary

Can claim:

- Historical GPU training path is verified on the local machine.
- Both LlamaFactory SFT and DPO smoke runs completed on `cuda:0`.
- The project now has fresh training-level evidence in addition to older training outputs.

Cannot claim:

- Cross-machine CUDA/conda reproduction is complete.
- The dedicated `llamafactory-train` environment is CUDA-ready.
- These smoke runs prove full-scale training quality or production readiness.

## Interview Takeaway

The correct interview framing is:

> I used the historical GPU environment to restore training-level evidence quickly, then kept the clean-room CUDA environment as a separate reproducibility backlog item. This avoids blocking the project on dependency installation while still preserving a strict claim boundary.
