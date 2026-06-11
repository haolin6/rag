# LlamaFactory Training CUDA Readiness

Generated date: 2026-05-06
Status: `cuda_ready_for_smoke`
Python: `C:\Users\haolin6\anaconda3\envs\new_project\python.exe`

## Summary

| Item | Value |
| --- | --- |
| `python_exists` | `True` |
| `nvidia_smi_visible` | `True` |
| `nvidia_driver_version` | `592.01` |
| `nvidia_reported_cuda_version` | `13.1` |
| `gpu_names` | `NVIDIA GeForce RTX 5080 ...` |
| `torch_version` | `2.10.0+cu130` |
| `torch_cuda_available` | `True` |
| `torch_cuda_device_count` | `1` |
| `torch_cuda_version` | `13.0` |
| `torch_is_cpu_build` | `False` |

## Recommendation

Run the smallest SFT smoke before any DPO smoke.

## Claim Boundary

- This report checks local hardware visibility and torch CUDA availability in the selected training env.
- It does not install or modify torch.
- It does not run SFT or DPO training.
- If status is `gpu_visible_but_torch_cpu_only`, the project can claim a visible NVIDIA GPU and a verified CPU torch training env, but not GPU training readiness.
