# LlamaFactory Training Environment Verification

Generated date: 2026-05-08
Status: `PASS`
Python: `C:\Users\haolin6\anaconda3\envs\llamafactory-train\python.exe`

## Summary

| Item | Value |
| --- | --- |
| `python_exists` | `True` |
| `import_ok` | `True` |
| `pip_check_ok` | `True` |
| `cli_exists` | `True` |
| `source_cli_exists` | `True` |
| `cli_or_source_exists` | `True` |
| `torch_cuda_available` | `False` |
| `torch_cuda_device_count` | `0` |
| `training_boundary` | `cpu_torch_import_only_training_smoke_not_verified` |

## Package Versions

| Package | Version |
| --- | --- |
| `torch` | `2.11.0` |
| `transformers` | `5.2.0` |
| `accelerate` | `1.11.0` |
| `peft` | `0.18.1` |
| `trl` | `0.24.0` |
| `datasets` | `4.0.0` |
| `llamafactory` | `0.9.5.dev0` |

## Pip Check

```text
No broken requirements found.
```

## Claim Boundary

- This report verifies the selected Python environment, core package imports, CLI/source availability, and `pip check`.
- It does not prove SFT or DPO training has run.
- If `torch_cuda_available = False`, do not claim GPU training readiness from this report.
