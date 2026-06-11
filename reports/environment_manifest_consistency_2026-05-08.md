# Environment Manifest Consistency Check

Generated date: 2026-05-08
Status: `PASS`

## Checks

| Check | Value |
| --- | --- |
| `full_ml_required_packages` | `['PyYAML', 'accelerate', 'datasets', 'huggingface-hub', 'langchain', 'langchain-core', 'numpy', 'pandas', 'peft', 'scikit-learn', 'sentence-transformers', 'torch', 'transformers', 'trl']` |
| `runtime_required_packages` | `['PyYAML', 'langchain', 'langchain-core', 'numpy', 'scikit-learn', 'scipy']` |
| `runtime_forbidden_heavy_packages` | `['accelerate', 'datasets', 'huggingface-hub', 'peft', 'safetensors', 'sentence-transformers', 'tokenizers', 'torch', 'transformers', 'trl']` |
| `full_ml_package_count` | `18` |
| `runtime_package_count` | `6` |
| `training_manifest_name` | `llamafactory-train` |
| `training_manifest_python_specs` | `['python=3.11']` |
| `training_manifest_cuda_torch_target` | `['--extra-index-url https://download.pytorch.org/whl/cu130', 'torch==2.11.0+cu130', 'torchvision==0.26.0+cu130', 'torchaudio==2.11.0+cu130']` |
| `dedicated_training_python` | `C:\Users\haolin6\anaconda3\envs\llamafactory-train\python.exe` |
| `dedicated_training_torch` | `2.11.0+cpu` |
| `dedicated_training_cuda_available` | `False` |
| `dedicated_training_boundary` | `cpu_torch_import_only_training_smoke_not_verified` |
| `cuda_readiness_status` | `gpu_visible_but_torch_cpu_only` |
| `boundary_separated` | `True` |

## Errors

- None

## Warnings

- dedicated llamafactory-train env is import-clean but not CUDA-ready; keep using historical GPU smoke evidence as a separate claim.
- dedicated CUDA readiness is 'gpu_visible_but_torch_cpu_only'; do not claim dedicated clean-room CUDA reproduction.

## Claim Boundary

Can claim:

- runtime/full-ML/training manifests are separated
- dedicated training manifest declares a CUDA torch target
- full-ML manifest matches the current clean-room preflight report
- dedicated llamafactory-train env is checked separately from historical GPU smoke evidence

Cannot claim:

- declaring a CUDA torch target in the manifest proves the existing env is CUDA-ready
- dedicated llamafactory-train clean-room CUDA reproduction is complete
- historical new_project GPU smoke evidence proves dedicated llamafactory-train CUDA readiness
- cross-machine CUDA/conda reproduction is proven
