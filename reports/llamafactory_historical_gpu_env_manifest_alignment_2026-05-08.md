# LlamaFactory Env Manifest Alignment

Generated date: 2026-05-08
Status: `PASS`
Alignment status: `aligned_cuda_target`
Manifest: `environment-llamafactory-historical-gpu.yml`
Python: `C:\Users\haolin6\anaconda3\envs\new_project\python.exe`

## Comparisons

| Package | Expected | Actual Metadata | Actual Runtime | Matched |
| --- | --- | --- | --- | --- |
| `torch` | `2.10.0+cu130` | `2.10.0+cu130` | `2.10.0+cu130` | `True` |
| `transformers` | `4.57.1` | `4.57.1` | `4.57.1` | `True` |
| `datasets` | `4.0.0` | `4.0.0` | `4.0.0` | `True` |
| `accelerate` | `1.11.0` | `1.11.0` | `1.11.0` | `True` |
| `peft` | `0.18.1` | `0.18.1` | `0.18.1` | `True` |
| `trl` | `0.24.0` | `0.24.0` | `0.24.0` | `True` |

## Torch Runtime

| Field | Value |
| --- | --- |
| `version` | `2.10.0+cu130` |
| `cuda_available` | `True` |
| `cuda_version` | `13.0` |
| `device_count` | `1` |

## Errors

- None

## Warnings

- None

## Claim Boundary

Can claim:

- The dedicated env is compared against the declared training manifest pins.
- Known CUDA torch mismatch is explicitly detected instead of hidden.

Cannot claim:

- Manifest pins alone prove the existing environment is CUDA-ready.
- A CPU torch build satisfies the CUDA torch target.
- Dedicated clean-room SFT/DPO smoke has run from this check.
