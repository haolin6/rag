# LlamaFactory Training Env Manifest Check

Generated date: 2026-05-08
Manifest: `environment-llamafactory-train.yml`
Status: `manifest_shape_passed`

## Checks

| Check | Value |
| --- | --- |
| `name` | `llamafactory-train` |
| `name_ok` | `True` |
| `python_specs` | `['python=3.11']` |
| `python_ok` | `True` |
| `has_pip` | `True` |
| `has_editable_llamafactory` | `True` |
| `has_cuda_torch_index` | `True` |
| `has_cuda_torch_pin` | `True` |
| `has_required_cuda_pins` | `True` |
| `has_required_training_pins` | `True` |

## Pip Entries

- `--extra-index-url https://download.pytorch.org/whl/cu130`
- `torch==2.11.0+cu130`
- `torchvision==0.26.0+cu130`
- `torchaudio==2.11.0+cu130`
- `transformers==5.2.0`
- `datasets==4.0.0`
- `accelerate==1.11.0`
- `peft==0.18.1`
- `trl==0.24.0`
- `-e ./repos/LlamaFactory`

## Claim Boundary

This validates manifest shape and declared CUDA torch target only; it does not create the environment, prove the installed env matches the manifest, or run training.
