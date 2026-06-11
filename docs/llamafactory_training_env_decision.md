# LlamaFactory Training Environment Decision

Current status: `training_env_import_verified`.

This document explains why the next training-reproducibility step should not be to directly install packages into the existing environments.

## Current Evidence

Relevant reports:

- `reports/llamafactory_cleanroom_preflight_2026-05-05.md`
- `reports/llamafactory_training_env_options_2026-05-05.md`
- `reports/llamafactory_training_env_verify_2026-05-05.md`
- `reports/project_verification_runner_2026-05-05.md`

Key facts:

- LlamaFactory assets are present: repo, configs, dataset mappings, JSONL data, model path, and historical output directories.
- `llamafactory.cli` can be imported if `repos/LlamaFactory/src` is added to `sys.path`.
- Upstream LlamaFactory requires `Python >= 3.11.0`.
- Current `.venv_full_ml_cleanroom` uses Python 3.10 and does not satisfy the upstream training environment spec.
- Base Anaconda Python is 3.13.5 and satisfies the Python version requirement, but it is not a dedicated project training environment and should not be polluted.
- `conda env list` currently fails in the Codex sandbox because conda's CUDA virtual package check hits a Windows permission error.
- A dedicated `llamafactory-train` Python 3.11 environment now exists and passes core package import checks and `pip check`.
- The dedicated env currently has `torch 2.11.0+cpu`; `torch_cuda_available = False`.

## Decision

Do not install LlamaFactory training dependencies into either:

- base Anaconda Python
- `.venv_full_ml_cleanroom`

Preferred next environment has been created for import-level verification:

> Use the dedicated Python 3.11 `llamafactory-train` environment for LlamaFactory checks. It verifies package imports and CLI presence, but it does not yet prove GPU readiness or training execution.

## Why Not Use Existing Environments

Base Anaconda Python:

- Pros: Python 3.13.5 satisfies `>=3.11`.
- Cons: It is a global/base environment, not isolated; installing PEFT/TRL/Accelerate for LlamaFactory could pollute unrelated workflows.

`.venv_full_ml_cleanroom`:

- Pros: It already verifies the project's full-ML inference/eval stack.
- Cons: It is Python 3.10 and has training packages pinned for the current project snapshot, not for upstream LlamaFactory.

## Safe Next Commands

Run the current assessment:

```powershell
.venv_full_ml_cleanroom\Scripts\python.exe scripts\assess_training_env_options.py --report-out reports\llamafactory_training_env_options_2026-05-05.md --json-out reports\llamafactory_training_env_options_2026-05-05.json
```

The dedicated environment now exists at:

```powershell
C:\Users\haolin6\anaconda3\envs\llamafactory-train\python.exe
```

Verify it with:

```powershell
.venv_full_ml_cleanroom\Scripts\python.exe scripts\verify_llamafactory_training_env.py --report-out reports\llamafactory_training_env_verify_2026-05-05.md --json-out reports\llamafactory_training_env_verify_2026-05-05.json
```

Then run the smallest smoke script first only if CPU/GPU constraints are acceptable:

```powershell
.\scripts\run_doc2dial_smoke_sft.ps1
```

Do not start with full SFT or DPO.

## Interview Claim Boundary

Can say:

- I assessed the LlamaFactory training environment gap instead of pretending clean-room training was done.
- I created and verified a dedicated Python 3.11 LlamaFactory training environment for imports, CLI presence, and `pip check`.
- The current blocker has moved from environment creation to training smoke execution and hardware/runtime readiness.
- I know the next reproducible step: run the smallest SFT smoke, but I will not claim it until it has actually completed.

Cannot say:

- LlamaFactory clean-room training has been completed.
- The current full-ML venv is a valid LlamaFactory training env.
- Base Python has been safely converted into a project-specific training env.
- GPU training readiness has been verified.
