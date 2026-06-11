# LlamaFactory Environment Boundary Regression Check

Generated date: 2026-05-08
Status: `PASS`

## Checks

| Check | Value |
| --- | --- |
| `training_env_verify_python` | `C:\Users\haolin6\anaconda3\envs\llamafactory-train\python.exe` |
| `training_cuda_readiness_python` | `C:\Users\haolin6\anaconda3\envs\llamafactory-train\python.exe` |
| `manifest_dedicated_training_python` | `C:\Users\haolin6\anaconda3\envs\llamafactory-train\python.exe` |
| `env_torch_version` | `2.11.0+cpu` |
| `env_cuda_available` | `False` |
| `cuda_readiness_status` | `gpu_visible_but_torch_cpu_only` |
| `environment_manifest_status` | `PASS` |
| `boundary_separated` | `True` |

## Errors

- None

## Warnings

- Dedicated env is import-clean but CPU-only; keep historical GPU evidence separate.

## Claim Boundary

Can claim:

- Dedicated llamafactory-train reports are checked independently from historical GPU smoke evidence.
- Historical GPU smoke evidence remains valid only for the historical GPU environment.

Cannot claim:

- Historical GPU smoke evidence proves dedicated llamafactory-train CUDA readiness.
- Dedicated clean-room CUDA SFT/DPO reproduction is complete unless a dedicated CUDA smoke exists.
