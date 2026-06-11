# LlamaFactory Training CUDA Readiness

Generated date: 2026-05-05
Status: `gpu_visible_but_torch_cpu_only`
Python: `C:\Users\haolin6\anaconda3\envs\llamafactory-train\python.exe`

## Summary

| Item | Value |
| --- | --- |
| `python_exists` | `True` |
| `nvidia_smi_visible` | `True` |
| `nvidia_driver_version` | `592.01` |
| `nvidia_reported_cuda_version` | `13.1` |
| `gpu_names` | `NVIDIA GeForce RTX 5080 ...` |
| `torch_version` | `2.11.0+cpu` |
| `torch_cuda_available` | `False` |
| `torch_cuda_device_count` | `0` |
| `torch_cuda_version` | `None` |
| `torch_is_cpu_build` | `True` |

## Recommendation

Install a CUDA-enabled torch build in the dedicated env before claiming GPU training readiness.

## Claim Boundary

- This report checks local hardware visibility and torch CUDA availability in the dedicated training env.
- It does not install or modify torch.
- It does not run SFT or DPO training.
- If status is `gpu_visible_but_torch_cpu_only`, the project can claim a visible NVIDIA GPU and a verified CPU torch training env, but not GPU training readiness.
