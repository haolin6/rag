# Full ML Clean-Room Install 2026-05-05

## 1. Purpose

This report verifies a fresh workspace venv after installing `requirements.txt`.
It is evidence that the project-level full ML manifest can install and import in this clean-room venv.

## 2. Environment

- Status: `PASS`
- Python executable: `C:\Users\haolin6\Desktop\new project\.venv_full_ml_cleanroom\Scripts\python.exe`
- Python version: `3.10.19 | packaged by Anaconda, Inc. | (main, Oct 21 2025, 16:41:31) [MSC v.1929 64 bit (AMD64)]`
- Platform: `Windows-10-10.0.26200-SP0`
- Requirements: `C:\Users\haolin6\Desktop\new project\requirements.txt`

## 3. Package Version And Import Check

| Package | Expected | Installed | Version Match | Import OK |
| --- | --- | --- | --- | --- |
| `torch` | `2.10.0+cu130` | `2.10.0+cu130` | `True` | `True` |
| `transformers` | `4.57.1` | `4.57.1` | `True` | `True` |
| `peft` | `0.7.1` | `0.7.1` | `True` | `True` |
| `accelerate` | `1.12.0` | `1.12.0` | `True` | `True` |
| `trl` | `0.13.0` | `0.13.0` | `True` | `True` |
| `safetensors` | `0.7.0` | `0.7.0` | `True` | `True` |
| `tokenizers` | `0.22.2` | `0.22.2` | `True` | `True` |
| `sentence-transformers` | `2.3.1` | `2.3.1` | `True` | `True` |
| `scikit-learn` | `1.5.1` | `1.5.1` | `True` | `True` |
| `scipy` | `1.15.3` | `1.15.3` | `True` | `True` |
| `numpy` | `1.26.4` | `1.26.4` | `True` | `True` |
| `pandas` | `2.3.3` | `2.3.3` | `True` | `True` |
| `PyYAML` | `6.0.3` | `6.0.3` | `True` | `True` |
| `datasets` | `3.6.0` | `3.6.0` | `True` | `True` |
| `huggingface-hub` | `0.36.2` | `0.36.2` | `True` | `True` |
| `tqdm` | `4.67.3` | `4.67.3` | `True` | `True` |
| `langchain` | `1.2.17` | `1.2.17` | `True` | `True` |
| `langchain-core` | `1.3.2` | `1.3.2` | `True` | `True` |

## 4. Pip Check

- Result: `True`

```text
No broken requirements found.
```

## 5. Torch / CUDA Runtime

- `available`: `True`
- `version`: `2.10.0+cu130`
- `cuda_available`: `True`
- `cuda_version`: `13.0`
- `device_count`: `1`
- `device_name_0`: `NVIDIA GeForce RTX 5080 Laptop GPU`

## 6. Disk Preflight

- `total_gb`: `951.64`
- `used_gb`: `870.45`
- `free_gb`: `81.19`

## 7. Claim Boundary

Verified by this report:

- The selected Python environment can import the full ML stack listed in `requirements.txt`.
- Installed versions match the pinned manifest in the current environment.
- `pip check` reports whether installed distributions have dependency conflicts.
- Torch/CUDA runtime availability is recorded for the current machine.

Not verified by this report:

- Conda-based clean-room creation; this report uses a workspace venv created from the verified Python 3.10 interpreter.
- CUDA wheel availability or driver compatibility on another machine.
- LlamaFactory end-to-end SFT/DPO training in a clean environment.
- Local model quality beyond previously recorded smoke/eval reports.
