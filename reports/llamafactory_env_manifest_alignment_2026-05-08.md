# LlamaFactory Env Manifest Alignment

Generated date: 2026-05-08
Status: `PASS`
Alignment status: `known_cuda_torch_mismatch`
Manifest: `environment-llamafactory-train.yml`
Python: `C:\Users\haolin6\anaconda3\envs\llamafactory-train\python.exe`

## Comparisons

| Package | Expected | Actual Metadata | Actual Runtime | Matched |
| --- | --- | --- | --- | --- |
| `torch` | `2.11.0+cu130` | `2.11.0` | `2.11.0+cpu` | `False` |
| `torchvision` | `0.26.0+cu130` | `0.26.0` | `0.26.0` | `False` |
| `torchaudio` | `2.11.0+cu130` | `2.11.0` | `2.11.0` | `False` |
| `transformers` | `5.2.0` | `5.2.0` | `5.2.0` | `True` |
| `datasets` | `4.0.0` | `4.0.0` | `4.0.0` | `True` |
| `accelerate` | `1.11.0` | `1.11.0` | `1.11.0` | `True` |
| `peft` | `0.18.1` | `0.18.1` | `0.18.1` | `True` |
| `trl` | `0.24.0` | `0.24.0` | `0.24.0` | `True` |

## Torch Runtime

| Field | Value |
| --- | --- |
| `version` | `2.11.0+cpu` |
| `cuda_available` | `False` |
| `cuda_version` | `None` |
| `device_count` | `0` |

## Errors

- None

## Warnings

- Manifest declares CUDA PyTorch packages, but the selected env currently does not match those CUDA pins.
- Do not claim dedicated CUDA readiness until torch.cuda.is_available() is true.

## Claim Boundary

Can claim:

- The dedicated env is compared against the declared training manifest pins.
- Known CUDA torch mismatch is explicitly detected instead of hidden.

Cannot claim:

- Manifest pins alone prove the existing environment is CUDA-ready.
- A CPU torch build satisfies the CUDA torch target.
- Dedicated clean-room SFT/DPO smoke has run from this check.
