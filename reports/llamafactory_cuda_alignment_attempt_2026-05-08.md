# LlamaFactory CUDA Alignment Attempt

Generated date: 2026-05-08
Status: `TIMEOUT_NO_ALIGNMENT`
Attempt status: `timeout`
Elapsed seconds: `3604.0`
Residual process action: `stopped_residual_llamafactory_train_python_processes`

## Post-Attempt State

| Check | Value |
| --- | --- |
| `torch` | `2.11.0+cpu` |
| `cuda_available` | `False` |
| `cuda_version` | `None` |
| `device_count` | `0` |
| `pip_check_ok` | `True` |
| `alignment_status` | `known_cuda_torch_mismatch` |
| `readiness_status` | `gpu_visible_but_torch_cpu_only` |

## Planned CUDA Packages

- `torch==2.11.0+cu130`
- `torchvision==0.26.0+cu130`
- `torchaudio==2.11.0+cu130`

## Claim Boundary

Can claim:

- A dedicated CUDA alignment attempt was made and timed out.
- The dedicated env remains importable and pip check still passes after cleanup.
- The dedicated env is still not CUDA-ready unless post_attempt_torch.cuda_available is true.

Cannot claim:

- The dedicated CUDA alignment completed.
- The dedicated env can run GPU training smoke.
- The historical GPU env proves this dedicated env is CUDA-ready.
