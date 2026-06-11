# LlamaFactory CUDA Alignment Plan

Generated date: 2026-05-08
Status: `READY_TO_ATTEMPT`
Current alignment status: `known_cuda_torch_mismatch`

## CUDA Packages

- `torch==2.11.0+cu130`
- `torchvision==0.26.0+cu130`
- `torchaudio==2.11.0+cu130`

## Install Command

```powershell
C:\Users\haolin6\anaconda3\envs\llamafactory-train\python.exe -m pip install --upgrade --force-reinstall --index-url https://download.pytorch.org/whl/cu130 --no-deps --retries 10 --timeout 120 --progress-bar off torch==2.11.0+cu130 torchvision==0.26.0+cu130 torchaudio==2.11.0+cu130
```

## Postcheck Commands

```powershell
C:\Users\haolin6\anaconda3\envs\llamafactory-train\python.exe -c "import torch, json; print(json.dumps({'torch': torch.__version__, 'cuda_available': torch.cuda.is_available(), 'cuda_version': torch.version.cuda, 'device_count': torch.cuda.device_count(), 'device_name': torch.cuda.get_device_name(0) if torch.cuda.is_available() else None}))"
```

```powershell
C:\Users\haolin6\anaconda3\envs\llamafactory-train\python.exe -m pip check
```

```powershell
.venv_full_ml_cleanroom\Scripts\python.exe scripts\check_llamafactory_env_manifest_alignment.py --manifest environment-llamafactory-train.yml --python C:\Users\haolin6\anaconda3\envs\llamafactory-train\python.exe --json-out reports\llamafactory_env_manifest_alignment_2026-05-08.json --report-out reports\llamafactory_env_manifest_alignment_2026-05-08.md
```

```powershell
.venv_full_ml_cleanroom\Scripts\python.exe scripts\run_project_verification.py --python .venv_full_ml_cleanroom\Scripts\python.exe --llamafactory-python C:\Users\haolin6\anaconda3\envs\llamafactory-train\python.exe
```

## Risk Controls

- Run only after confirming no pip/python install process is still active.
- Use a long timeout because CUDA wheels are large and the previous install attempt timed out.
- After install, verify torch.cuda.is_available(), pip check, manifest alignment, and full verifier.
- If install times out, re-check current torch state and do not claim dedicated CUDA readiness.

## Claim Boundary

Can claim:

- A deterministic CUDA alignment command sequence is documented.
- The current mismatch is known and testable.

Cannot claim:

- The dedicated env has been aligned until the install and postchecks pass.
- The historical GPU env proves this dedicated env is CUDA-ready.
