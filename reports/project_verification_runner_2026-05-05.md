# Project Verification Runner Report

Generated date: 2026-05-05
Python: `C:\Users\haolin6\Desktop\new project\.venv_full_ml_cleanroom\Scripts\python.exe`
Overall status: `passed`

## Purpose

This report runs the non-heavy verification control plane for the interview project. It verifies source compilation, full-ML environment preflight, LlamaFactory training-readiness preflight, training-environment option assessment, training-environment manifest shape, LlamaFactory smoke-script syntax, dedicated LlamaFactory training-env imports, training CUDA readiness, interview demo smoke, manual-review pack summary, manual-review sample10 generation, sample10 validation, and sample10 review-form generation.

It does not run LlamaFactory end-to-end training or prove cross-machine CUDA reproducibility.

## Summary

| Item | Value |
| --- | --- |
| `manual_review_status` | `no_completed_human_labels` |
| `manual_review_fully_scored_rows` | `0` |
| `manual_review_sample10_status` | `no_completed_human_labels` |
| `manual_review_sample10_fully_scored_rows` | `0` |
| `manual_review_sample10_validation_status` | `incomplete_no_review_values` |
| `manual_review_sample10_validation_fully_valid_rows` | `0` |
| `manual_review_sample10_form_exists` | `True` |
| `interview_demo_status` | `passed` |
| `full_ml_preflight_status` | `PASS` |
| `llamafactory_readiness` | `structural_assets_ready_but_environment_spec_mismatch` |
| `llamafactory_end_to_end_training_status` | `not_run_heavy_boundary` |
| `llamafactory_training_env_recommendation` | `create_dedicated_py311_or_py312_training_env` |
| `llamafactory_training_env_manifest_status` | `manifest_shape_passed` |
| `llamafactory_training_env_verify_status` | `PASS` |
| `llamafactory_training_env_torch_cuda_available` | `False` |
| `llamafactory_training_env_boundary` | `cpu_torch_import_only_training_smoke_not_verified` |
| `llamafactory_training_cuda_readiness_status` | `gpu_visible_but_torch_cpu_only` |
| `llamafactory_training_cuda_recommendation` | `Install a CUDA-enabled torch build in the dedicated env before claiming GPU training readiness.` |

## Artifact Checks

| Artifact | Exists | Type |
| --- | --- | --- |
| `requirements-runtime.txt` | `True` | `file` |
| `requirements.txt` | `True` | `file` |
| `environment-llamafactory-train.yml` | `True` | `file` |
| `docs/environment_reproducibility.md` | `True` | `file` |
| `docs/project_handbook.md` | `True` | `file` |
| `docs/verification_matrix.md` | `True` | `file` |
| `docs/interview_gap_backlog.md` | `True` | `file` |
| `docs/unified_architecture.md` | `True` | `file` |
| `docs/manual_quality_review_protocol.md` | `True` | `file` |
| `docs/manual_quality_review_handoff.md` | `True` | `file` |
| `docs/llamafactory_training_smoke_plan.md` | `True` | `file` |
| `scripts/run_doc2dial_smoke_sft.ps1` | `True` | `file` |
| `scripts/run_preference_dpo_smoke.ps1` | `True` | `file` |
| `reports/interview/5分钟现场演示脚本.md` | `True` | `file` |
| `reports/interview/english_resume_and_pitch.md` | `True` | `file` |
| `reports/interview/claim_boundary_cheat_sheet.md` | `True` | `file` |
| `reports/manual_quality_review_pack_v1.csv` | `True` | `file` |
| `reports/manual_quality_review_summary_v1.md` | `True` | `file` |
| `reports/manual_quality_review_sample10_v1.csv` | `True` | `file` |
| `reports/manual_quality_review_sample10_form_v1.md` | `True` | `file` |
| `reports/manual_quality_review_sample10_validation_v1.md` | `True` | `file` |
| `reports/manual_quality_review_sample10_validation_v1.json` | `True` | `file` |
| `reports/manual_quality_review_sample10_summary_v1.md` | `True` | `file` |
| `reports/interview_demo_runner_2026-05-05.md` | `True` | `file` |
| `reports/llamafactory_cleanroom_preflight_2026-05-05.md` | `True` | `file` |
| `reports/llamafactory_training_env_options_2026-05-05.md` | `True` | `file` |
| `reports/llamafactory_training_env_manifest_check_2026-05-05.md` | `True` | `file` |
| `reports/llamafactory_training_env_verify_2026-05-05.md` | `True` | `file` |
| `reports/llamafactory_training_env_verify_2026-05-05.json` | `True` | `file` |
| `reports/llamafactory_training_cuda_readiness_2026-05-05.md` | `True` | `file` |
| `reports/llamafactory_training_cuda_readiness_2026-05-05.json` | `True` | `file` |
| `repos/LlamaFactory/pyproject.toml` | `True` | `file` |
| `repos/tau2-bench` | `True` | `directory` |

## Command Steps

### compile_sources

- Status: `passed`
- Return code: `0`
- Elapsed seconds: `0.08`

Command:

```powershell
"C:\Users\haolin6\Desktop\new project\.venv_full_ml_cleanroom\Scripts\python.exe" -m compileall src scripts
```

Stdout:

```text
Listing 'src'...
Listing 'src\\agents'...
Listing 'src\\analysis'...
Listing 'src\\eval'...
Listing 'src\\inference'...
Listing 'src\\rag'...
Listing 'src\\runtime'...
Listing 'src\\tools'...
Listing 'src\\training'...
Listing 'scripts'...
Compiling 'scripts\\run_project_verification.py'...

```

### full_ml_preflight

- Status: `passed`
- Return code: `0`
- Elapsed seconds: `7.16`

Command:

```powershell
"C:\Users\haolin6\Desktop\new project\.venv_full_ml_cleanroom\Scripts\python.exe" scripts/verify_full_ml_env.py --workspace . --requirements requirements.txt --report-out "C:\Users\haolin6\Desktop\new project\reports\project_verification_full_ml_preflight_2026-05-05.md" --json-out "C:\Users\haolin6\Desktop\new project\reports\project_verification_full_ml_preflight_2026-05-05.json"
```

Stdout:

```text

```

### llamafactory_cleanroom_preflight

- Status: `passed`
- Return code: `0`
- Elapsed seconds: `0.26`

Command:

```powershell
"C:\Users\haolin6\Desktop\new project\.venv_full_ml_cleanroom\Scripts\python.exe" scripts/assess_llamafactory_cleanroom.py --report-out "C:\Users\haolin6\Desktop\new project\reports\llamafactory_cleanroom_preflight_2026-05-05.md" --json-out "C:\Users\haolin6\Desktop\new project\reports\llamafactory_cleanroom_preflight_2026-05-05.json"
```

Stdout:

```text
readiness: structural_assets_ready_but_environment_spec_mismatch
end_to_end_training_status: not_run_heavy_boundary
wrote markdown report to C:\Users\haolin6\Desktop\new project\reports\llamafactory_cleanroom_preflight_2026-05-05.md
wrote json report to C:\Users\haolin6\Desktop\new project\reports\llamafactory_cleanroom_preflight_2026-05-05.json

```

### llamafactory_training_env_options

- Status: `passed`
- Return code: `0`
- Elapsed seconds: `3.08`

Command:

```powershell
"C:\Users\haolin6\Desktop\new project\.venv_full_ml_cleanroom\Scripts\python.exe" scripts/assess_training_env_options.py --report-out "C:\Users\haolin6\Desktop\new project\reports\llamafactory_training_env_options_2026-05-05.md" --json-out "C:\Users\haolin6\Desktop\new project\reports\llamafactory_training_env_options_2026-05-05.json"
```

Stdout:

```text
recommendation: create_dedicated_py311_or_py312_training_env
wrote markdown report to C:\Users\haolin6\Desktop\new project\reports\llamafactory_training_env_options_2026-05-05.md
wrote json report to C:\Users\haolin6\Desktop\new project\reports\llamafactory_training_env_options_2026-05-05.json

```

### llamafactory_training_env_manifest_check

- Status: `passed`
- Return code: `0`
- Elapsed seconds: `0.08`

Command:

```powershell
"C:\Users\haolin6\Desktop\new project\.venv_full_ml_cleanroom\Scripts\python.exe" scripts/validate_training_env_manifest.py --manifest environment-llamafactory-train.yml --report-out "C:\Users\haolin6\Desktop\new project\reports\llamafactory_training_env_manifest_check_2026-05-05.md" --json-out "C:\Users\haolin6\Desktop\new project\reports\llamafactory_training_env_manifest_check_2026-05-05.json"
```

Stdout:

```text
status: manifest_shape_passed
wrote markdown report to C:\Users\haolin6\Desktop\new project\reports\llamafactory_training_env_manifest_check_2026-05-05.md
wrote json report to C:\Users\haolin6\Desktop\new project\reports\llamafactory_training_env_manifest_check_2026-05-05.json

```

### parse_llamafactory_smoke_scripts

- Status: `passed`
- Return code: `0`
- Elapsed seconds: `0.36`

Command:

```powershell
powershell.exe -NoProfile -Command "$null = [scriptblock]::Create((Get-Content -Raw -Encoding UTF8 'scripts\run_doc2dial_smoke_sft.ps1')); $null = [scriptblock]::Create((Get-Content -Raw -Encoding UTF8 'scripts\run_preference_dpo_smoke.ps1')); 'POWERSHELL_SMOKE_SCRIPTS_PARSE_OK'"
```

Stdout:

```text
POWERSHELL_SMOKE_SCRIPTS_PARSE_OK

```

### llamafactory_training_env_verify

- Status: `passed`
- Return code: `0`
- Elapsed seconds: `6.70`

Command:

```powershell
"C:\Users\haolin6\Desktop\new project\.venv_full_ml_cleanroom\Scripts\python.exe" scripts/verify_llamafactory_training_env.py --report-out "C:\Users\haolin6\Desktop\new project\reports\llamafactory_training_env_verify_2026-05-05.md" --json-out "C:\Users\haolin6\Desktop\new project\reports\llamafactory_training_env_verify_2026-05-05.json"
```

Stdout:

```text
status: PASS
import_ok: True
pip_check_ok: True
training_boundary: cpu_torch_import_only_training_smoke_not_verified
wrote markdown report to C:\Users\haolin6\Desktop\new project\reports\llamafactory_training_env_verify_2026-05-05.md
wrote json report to C:\Users\haolin6\Desktop\new project\reports\llamafactory_training_env_verify_2026-05-05.json

```

### llamafactory_training_cuda_readiness

- Status: `passed`
- Return code: `0`
- Elapsed seconds: `1.57`

Command:

```powershell
"C:\Users\haolin6\Desktop\new project\.venv_full_ml_cleanroom\Scripts\python.exe" scripts/assess_training_cuda_readiness.py --report-out "C:\Users\haolin6\Desktop\new project\reports\llamafactory_training_cuda_readiness_2026-05-05.md" --json-out "C:\Users\haolin6\Desktop\new project\reports\llamafactory_training_cuda_readiness_2026-05-05.json"
```

Stdout:

```text
status: gpu_visible_but_torch_cpu_only
recommendation: Install a CUDA-enabled torch build in the dedicated env before claiming GPU training readiness.
wrote markdown report to C:\Users\haolin6\Desktop\new project\reports\llamafactory_training_cuda_readiness_2026-05-05.md
wrote json report to C:\Users\haolin6\Desktop\new project\reports\llamafactory_training_cuda_readiness_2026-05-05.json

```

### interview_demo_runner

- Status: `passed`
- Return code: `0`
- Elapsed seconds: `20.89`

Command:

```powershell
"C:\Users\haolin6\Desktop\new project\.venv_full_ml_cleanroom\Scripts\python.exe" scripts/run_interview_demo.py --report-out "C:\Users\haolin6\Desktop\new project\reports\interview_demo_runner_2026-05-05.md" --json-out "C:\Users\haolin6\Desktop\new project\reports\interview_demo_runner_2026-05-05.json"
```

Stdout:

```text
running single_domain_medicare_chat...
running cross_domain_fallback_chat...
running domain_router_eval...
running paraphrase_boundary_eval...
wrote markdown report to C:\Users\haolin6\Desktop\new project\reports\interview_demo_runner_2026-05-05.md
wrote json report to C:\Users\haolin6\Desktop\new project\reports\interview_demo_runner_2026-05-05.json

```

### manual_review_summary

- Status: `passed`
- Return code: `0`
- Elapsed seconds: `0.07`

Command:

```powershell
"C:\Users\haolin6\Desktop\new project\.venv_full_ml_cleanroom\Scripts\python.exe" -m src.eval.summarize_manual_review --input-csv "C:\Users\haolin6\Desktop\new project\reports\manual_quality_review_pack_v1.csv" --report-out "C:\Users\haolin6\Desktop\new project\reports\manual_quality_review_summary_v1.md" --json-out "C:\Users\haolin6\Desktop\new project\reports\manual_quality_review_summary_v1.json"
```

Stdout:

```text
status: no_completed_human_labels
fully_scored_rows: 0
wrote markdown report to C:\Users\haolin6\Desktop\new project\reports\manual_quality_review_summary_v1.md
wrote json report to C:\Users\haolin6\Desktop\new project\reports\manual_quality_review_summary_v1.json

```

### manual_review_sample10

- Status: `passed`
- Return code: `0`
- Elapsed seconds: `0.07`

Command:

```powershell
"C:\Users\haolin6\Desktop\new project\.venv_full_ml_cleanroom\Scripts\python.exe" -m src.eval.build_manual_review_subset --input-csv "C:\Users\haolin6\Desktop\new project\reports\manual_quality_review_pack_v1.csv" --output-csv "C:\Users\haolin6\Desktop\new project\reports\manual_quality_review_sample10_v1.csv" --report-out "C:\Users\haolin6\Desktop\new project\reports\manual_quality_review_sample10_v1.md" --max-rows 10
```

Stdout:

```text
selected_rows: 10
wrote csv to C:\Users\haolin6\Desktop\new project\reports\manual_quality_review_sample10_v1.csv
wrote report to C:\Users\haolin6\Desktop\new project\reports\manual_quality_review_sample10_v1.md

```

### manual_review_sample10_summary

- Status: `passed`
- Return code: `0`
- Elapsed seconds: `0.07`

Command:

```powershell
"C:\Users\haolin6\Desktop\new project\.venv_full_ml_cleanroom\Scripts\python.exe" -m src.eval.summarize_manual_review --input-csv "C:\Users\haolin6\Desktop\new project\reports\manual_quality_review_sample10_v1.csv" --report-out "C:\Users\haolin6\Desktop\new project\reports\manual_quality_review_sample10_summary_v1.md" --json-out "C:\Users\haolin6\Desktop\new project\reports\manual_quality_review_sample10_summary_v1.json"
```

Stdout:

```text
status: no_completed_human_labels
fully_scored_rows: 0
wrote markdown report to C:\Users\haolin6\Desktop\new project\reports\manual_quality_review_sample10_summary_v1.md
wrote json report to C:\Users\haolin6\Desktop\new project\reports\manual_quality_review_sample10_summary_v1.json

```

### manual_review_sample10_validation

- Status: `passed`
- Return code: `0`
- Elapsed seconds: `0.07`

Command:

```powershell
"C:\Users\haolin6\Desktop\new project\.venv_full_ml_cleanroom\Scripts\python.exe" -m src.eval.validate_manual_review --input-csv "C:\Users\haolin6\Desktop\new project\reports\manual_quality_review_sample10_v1.csv" --report-out "C:\Users\haolin6\Desktop\new project\reports\manual_quality_review_sample10_validation_v1.md" --json-out "C:\Users\haolin6\Desktop\new project\reports\manual_quality_review_sample10_validation_v1.json"
```

Stdout:

```text
status: incomplete_no_review_values
fully_valid_rows: 0
rows_with_invalid_values: 0
wrote markdown report to C:\Users\haolin6\Desktop\new project\reports\manual_quality_review_sample10_validation_v1.md
wrote json report to C:\Users\haolin6\Desktop\new project\reports\manual_quality_review_sample10_validation_v1.json

```

### manual_review_sample10_form

- Status: `passed`
- Return code: `0`
- Elapsed seconds: `0.06`

Command:

```powershell
"C:\Users\haolin6\Desktop\new project\.venv_full_ml_cleanroom\Scripts\python.exe" -m src.eval.build_manual_review_form --input-csv "C:\Users\haolin6\Desktop\new project\reports\manual_quality_review_sample10_v1.csv" --report-out "C:\Users\haolin6\Desktop\new project\reports\manual_quality_review_sample10_form_v1.md"
```

Stdout:

```text
cases: 10
wrote review form to C:\Users\haolin6\Desktop\new project\reports\manual_quality_review_sample10_form_v1.md

```

## Heavy Boundaries

| Item | Status | Reason |
| --- | --- | --- |
| `LlamaFactory end-to-end SFT/DPO clean-room training` | `not_run_heavy_boundary` | Requires training-time GPU/runtime validation and should not be implied by smoke checks. |
| `Fresh conda environment creation on another machine` | `not_run_heavy_boundary` | Current clean-room evidence is workspace venv based and machine-specific. |

## Claim Boundary

Can claim:

- A project-level non-heavy verification runner exists and completed successfully.
- The runner checks compile, full-ML preflight, interview demo, and manual-review summary paths.

Cannot claim from this runner:

- Completed human review labels.
- LlamaFactory end-to-end SFT/DPO clean-room training.
- Production-grade deployment or cross-machine CUDA reproducibility.
