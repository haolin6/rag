# Project Verification Runner Report

Generated date: 2026-05-08
Python: `.venv_full_ml_cleanroom\Scripts\python.exe`
Overall status: `passed`

## Purpose

This report runs the non-heavy verification control plane for the interview project. It verifies source compilation, full-ML environment preflight, LlamaFactory training-readiness preflight, training-environment option assessment, training-environment manifest shape, LlamaFactory smoke-script syntax, selected LlamaFactory training-env imports, training CUDA readiness, environment manifest consistency, dedicated LlamaFactory env-manifest alignment, historical GPU env-manifest alignment, dedicated CUDA alignment plan, LlamaFactory environment-boundary regression, interview demo smoke, LangChain local-model evidence, manual-review pack summary, manual-review sample10 generation, sample10 validation, goal gap classification, and sample10 review-form generation.

It does not run LlamaFactory end-to-end training or prove cross-machine CUDA reproducibility.

## Summary

| Item | Value |
| --- | --- |
| `manual_review_status` | `manual_gate_passed` |
| `manual_review_fully_scored_rows` | `48` |
| `manual_review_validation_status` | `complete_valid_review_values` |
| `manual_review_validation_rows_with_provenance` | `48` |
| `manual_review_pack_source_consistency_status` | `PASS` |
| `manual_review_pack_source_consistency_mismatch_count` | `0` |
| `manual_review_full48_provenance_check_status` | `PASS` |
| `manual_review_full48_reviewed_rows` | `48` |
| `manual_review_preservation_check_status` | `PASS` |
| `manual_review_sample10_status` | `manual_gate_passed` |
| `manual_review_sample10_fully_scored_rows` | `10` |
| `manual_review_sample10_validation_status` | `complete_valid_review_values` |
| `manual_review_sample10_validation_fully_valid_rows` | `10` |
| `manual_review_sample10_validation_rows_with_provenance` | `10` |
| `manual_review_sample10_provenance_check_status` | `PASS` |
| `manual_review_sample10_provenance` | `assistant_assisted_source_check_2026-05-08` |
| `manual_review_sample10_subset_consistency_status` | `PASS` |
| `manual_review_sample10_subset_consistency_mismatch_count` | `0` |
| `manual_review_sample10_form_exists` | `True` |
| `project_claim_gates_status` | `PASS` |
| `document_claim_staleness_status` | `SYNCED` |
| `document_claim_staleness_findings` | `0` |
| `goal_completion_audit_status` | `COMPLETE` |
| `goal_completion_audit_open_gaps` | `0` |
| `goal_gap_classification_status` | `PASS` |
| `remaining_work_class` | `none_goal_complete` |
| `project_artifact_manifest_file_count` | `150` |
| `project_artifact_manifest_check_status` | `PASS` |
| `interview_demo_status` | `passed` |
| `full_ml_preflight_status` | `PASS` |
| `llamafactory_readiness` | `structural_assets_ready_but_environment_spec_mismatch` |
| `llamafactory_end_to_end_training_status` | `not_run_heavy_boundary` |
| `llamafactory_training_env_recommendation` | `dedicated_env_import_ready_but_cpu_only_use_historical_gpu_for_current_smoke` |
| `llamafactory_training_env_manifest_status` | `manifest_shape_passed` |
| `llamafactory_training_env_verify_status` | `PASS` |
| `llamafactory_training_env_python` | `C:\Users\haolin6\anaconda3\envs\llamafactory-train\python.exe` |
| `llamafactory_training_env_torch_cuda_available` | `False` |
| `llamafactory_training_env_boundary` | `cpu_torch_import_only_training_smoke_not_verified` |
| `llamafactory_training_cuda_readiness_status` | `gpu_visible_but_torch_cpu_only` |
| `llamafactory_training_cuda_recommendation` | `Install a CUDA-enabled torch build in the dedicated env before claiming GPU training readiness.` |
| `llamafactory_gpu_smoke_evidence_status` | `PASS` |
| `llamafactory_env_manifest_alignment_status` | `PASS` |
| `llamafactory_env_manifest_alignment` | `known_cuda_torch_mismatch` |
| `llamafactory_historical_gpu_env_manifest_alignment_status` | `PASS` |
| `llamafactory_historical_gpu_env_manifest_alignment` | `aligned_cuda_target` |
| `llamafactory_cuda_alignment_plan_status` | `READY_TO_ATTEMPT` |
| `llamafactory_cuda_alignment_attempt_status` | `TIMEOUT_NO_ALIGNMENT` |
| `llamafactory_env_boundary_regression_status` | `PASS` |
| `environment_manifest_consistency_status` | `PASS` |
| `environment_manifest_boundary_separated` | `True` |
| `environment_reproducibility_claim_policy_status` | `PASS` |
| `environment_reproducibility_level` | `claim_safe_with_dedicated_cuda_boundary` |
| `langchain_local_model_gate_status` | `PASS` |
| `langchain_local_model_quality_case_count` | `32` |
| `langchain_local_model_warning_count` | `1` |
| `llamafactory_gpu_smoke_report` | `reports/llamafactory_gpu_smoke_2026-05-06.json` |
| `llamafactory_gpu_smoke_status` | `pass` |
| `llamafactory_gpu_smoke_sft_status` | `pass` |
| `llamafactory_gpu_smoke_dpo_status` | `pass` |

## Artifact Checks

| Artifact | Exists | Type |
| --- | --- | --- |
| `requirements-runtime.txt` | `True` | `file` |
| `requirements.txt` | `True` | `file` |
| `environment-llamafactory-train.yml` | `True` | `file` |
| `environment-llamafactory-historical-gpu.yml` | `True` | `file` |
| `docs/environment_reproducibility.md` | `True` | `file` |
| `docs/project_handbook.md` | `True` | `file` |
| `docs/verification_matrix.md` | `True` | `file` |
| `docs/interview_gap_backlog.md` | `True` | `file` |
| `docs/unified_architecture.md` | `True` | `file` |
| `docs/manual_quality_review_protocol.md` | `True` | `file` |
| `docs/manual_quality_review_handoff.md` | `True` | `file` |
| `docs/manual_quality_review_sample10_quickstart.md` | `True` | `file` |
| `docs/llamafactory_training_smoke_plan.md` | `True` | `file` |
| `scripts/apply_assisted_full_manual_review_labels.py` | `True` | `file` |
| `src/eval/manual_review_cli.py` | `True` | `file` |
| `scripts/check_environment_manifest_consistency.py` | `True` | `file` |
| `scripts/check_environment_reproducibility_claim_policy.py` | `True` | `file` |
| `scripts/check_langchain_local_model_gate.py` | `True` | `file` |
| `scripts/check_llamafactory_env_manifest_alignment.py` | `True` | `file` |
| `scripts/build_llamafactory_cuda_alignment_plan.py` | `True` | `file` |
| `scripts/build_llamafactory_cuda_alignment_attempt_report.py` | `True` | `file` |
| `scripts/check_llamafactory_gpu_smoke_evidence.py` | `True` | `file` |
| `scripts/check_llamafactory_env_boundary_regression.py` | `True` | `file` |
| `scripts/check_manual_review_provenance.py` | `True` | `file` |
| `scripts/check_manual_review_subset_consistency.py` | `True` | `file` |
| `scripts/check_manual_review_pack_sources.py` | `True` | `file` |
| `scripts/check_manual_review_preservation.py` | `True` | `file` |
| `scripts/check_project_claim_gates.py` | `True` | `file` |
| `scripts/build_project_artifact_manifest.py` | `True` | `file` |
| `scripts/check_project_artifact_manifest.py` | `True` | `file` |
| `scripts/build_goal_completion_audit.py` | `True` | `file` |
| `scripts/check_goal_gap_classification.py` | `True` | `file` |
| `scripts/check_document_claim_staleness.py` | `True` | `file` |
| `scripts/run_doc2dial_smoke_sft.ps1` | `True` | `file` |
| `scripts/run_preference_dpo_smoke.ps1` | `True` | `file` |
| `reports/interview/5分钟现场演示脚本.md` | `True` | `file` |
| `reports/interview/english_resume_and_pitch.md` | `True` | `file` |
| `reports/interview/claim_boundary_cheat_sheet.md` | `True` | `file` |
| `reports/manual_quality_review_pack_v1.csv` | `True` | `file` |
| `reports/manual_quality_review_summary_v1.md` | `True` | `file` |
| `reports/manual_quality_review_validation_v1.md` | `True` | `file` |
| `reports/manual_quality_review_validation_v1.json` | `True` | `file` |
| `reports/manual_quality_review_pack_source_consistency_v1.json` | `True` | `file` |
| `reports/manual_quality_review_preservation_check_v1.json` | `True` | `file` |
| `reports/manual_quality_review_full48_label_application_v1.md` | `True` | `file` |
| `reports/manual_quality_review_full48_label_application_v1.json` | `True` | `file` |
| `reports/manual_quality_review_full48_provenance_check_v1.json` | `True` | `file` |
| `reports/project_claim_gates_2026-05-08.json` | `True` | `file` |
| `reports/project_artifact_manifest_2026-05-08.json` | `True` | `file` |
| `reports/project_artifact_manifest_check_2026-05-08.json` | `True` | `file` |
| `reports/goal_completion_audit_2026-05-08.md` | `True` | `file` |
| `reports/goal_completion_audit_2026-05-08.json` | `True` | `file` |
| `reports/goal_gap_classification_2026-05-08.md` | `True` | `file` |
| `reports/goal_gap_classification_2026-05-08.json` | `True` | `file` |
| `reports/document_claim_staleness_2026-05-08.md` | `True` | `file` |
| `reports/document_claim_staleness_2026-05-08.json` | `True` | `file` |
| `reports/manual_quality_review_sample10_v1.csv` | `True` | `file` |
| `reports/manual_quality_review_sample10_form_v1.md` | `True` | `file` |
| `reports/manual_quality_review_sample10_validation_v1.md` | `True` | `file` |
| `reports/manual_quality_review_sample10_validation_v1.json` | `True` | `file` |
| `reports/manual_quality_review_sample10_summary_v1.md` | `True` | `file` |
| `reports/manual_quality_review_sample10_provenance_check_v1.json` | `True` | `file` |
| `reports/manual_quality_review_sample10_subset_consistency_v1.json` | `True` | `file` |
| `reports/interview_demo_runner_2026-05-08.md` | `True` | `file` |
| `reports/llamafactory_cleanroom_preflight_2026-05-08.md` | `True` | `file` |
| `reports/llamafactory_training_env_options_2026-05-08.md` | `True` | `file` |
| `reports/llamafactory_training_env_manifest_check_2026-05-08.md` | `True` | `file` |
| `reports/llamafactory_training_env_verify_2026-05-08.md` | `True` | `file` |
| `reports/llamafactory_training_env_verify_2026-05-08.json` | `True` | `file` |
| `reports/llamafactory_training_cuda_readiness_2026-05-08.md` | `True` | `file` |
| `reports/llamafactory_training_cuda_readiness_2026-05-08.json` | `True` | `file` |
| `reports/llamafactory_env_manifest_alignment_2026-05-08.md` | `True` | `file` |
| `reports/llamafactory_env_manifest_alignment_2026-05-08.json` | `True` | `file` |
| `reports/llamafactory_historical_gpu_env_manifest_alignment_2026-05-08.md` | `True` | `file` |
| `reports/llamafactory_historical_gpu_env_manifest_alignment_2026-05-08.json` | `True` | `file` |
| `reports/llamafactory_cuda_alignment_plan_2026-05-08.md` | `True` | `file` |
| `reports/llamafactory_cuda_alignment_plan_2026-05-08.json` | `True` | `file` |
| `reports/llamafactory_cuda_alignment_attempt_2026-05-08.md` | `True` | `file` |
| `reports/llamafactory_cuda_alignment_attempt_2026-05-08.json` | `True` | `file` |
| `reports/llamafactory_gpu_smoke_evidence_check_2026-05-08.md` | `True` | `file` |
| `reports/llamafactory_gpu_smoke_evidence_check_2026-05-08.json` | `True` | `file` |
| `reports/llamafactory_env_boundary_regression_2026-05-08.md` | `True` | `file` |
| `reports/llamafactory_env_boundary_regression_2026-05-08.json` | `True` | `file` |
| `reports/environment_manifest_consistency_2026-05-08.md` | `True` | `file` |
| `reports/environment_manifest_consistency_2026-05-08.json` | `True` | `file` |
| `reports/environment_reproducibility_claim_policy_2026-05-08.md` | `True` | `file` |
| `reports/environment_reproducibility_claim_policy_2026-05-08.json` | `True` | `file` |
| `reports/langchain_local_model_gate_2026-05-08.md` | `True` | `file` |
| `reports/langchain_local_model_gate_2026-05-08.json` | `True` | `file` |
| `reports/llamafactory_gpu_smoke_2026-05-06.md` | `True` | `file` |
| `reports/llamafactory_gpu_smoke_2026-05-06.json` | `True` | `file` |
| `repos/LlamaFactory/pyproject.toml` | `True` | `file` |
| `repos/tau2-bench` | `True` | `directory` |

## Command Steps

### compile_sources

- Status: `passed`
- Return code: `0`
- Elapsed seconds: `0.09`

Command:

```powershell
.venv_full_ml_cleanroom\Scripts\python.exe -m compileall src scripts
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
Compiling 'scripts\\build_goal_completion_audit.py'...
Compiling 'scripts\\check_goal_gap_classification.py'...
Compiling 'scripts\\check_project_claim_gates.py'...

```

### full_ml_preflight

- Status: `passed`
- Return code: `0`
- Elapsed seconds: `7.05`

Command:

```powershell
.venv_full_ml_cleanroom\Scripts\python.exe scripts/verify_full_ml_env.py --workspace . --requirements requirements.txt --report-out "C:\Users\haolin6\Desktop\new project\reports\project_verification_full_ml_preflight_2026-05-08.md" --json-out "C:\Users\haolin6\Desktop\new project\reports\project_verification_full_ml_preflight_2026-05-08.json"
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
.venv_full_ml_cleanroom\Scripts\python.exe scripts/assess_llamafactory_cleanroom.py --report-out "C:\Users\haolin6\Desktop\new project\reports\llamafactory_cleanroom_preflight_2026-05-08.md" --json-out "C:\Users\haolin6\Desktop\new project\reports\llamafactory_cleanroom_preflight_2026-05-08.json"
```

Stdout:

```text
readiness: structural_assets_ready_but_environment_spec_mismatch
end_to_end_training_status: not_run_heavy_boundary
wrote markdown report to C:\Users\haolin6\Desktop\new project\reports\llamafactory_cleanroom_preflight_2026-05-08.md
wrote json report to C:\Users\haolin6\Desktop\new project\reports\llamafactory_cleanroom_preflight_2026-05-08.json

```

### llamafactory_training_env_options

- Status: `passed`
- Return code: `0`
- Elapsed seconds: `12.49`

Command:

```powershell
.venv_full_ml_cleanroom\Scripts\python.exe scripts/assess_training_env_options.py --report-out "C:\Users\haolin6\Desktop\new project\reports\llamafactory_training_env_options_2026-05-08.md" --json-out "C:\Users\haolin6\Desktop\new project\reports\llamafactory_training_env_options_2026-05-08.json"
```

Stdout:

```text
recommendation: dedicated_env_import_ready_but_cpu_only_use_historical_gpu_for_current_smoke
wrote markdown report to C:\Users\haolin6\Desktop\new project\reports\llamafactory_training_env_options_2026-05-08.md
wrote json report to C:\Users\haolin6\Desktop\new project\reports\llamafactory_training_env_options_2026-05-08.json

```

### llamafactory_training_env_manifest_check

- Status: `passed`
- Return code: `0`
- Elapsed seconds: `0.08`

Command:

```powershell
.venv_full_ml_cleanroom\Scripts\python.exe scripts/validate_training_env_manifest.py --manifest environment-llamafactory-train.yml --report-out "C:\Users\haolin6\Desktop\new project\reports\llamafactory_training_env_manifest_check_2026-05-08.md" --json-out "C:\Users\haolin6\Desktop\new project\reports\llamafactory_training_env_manifest_check_2026-05-08.json"
```

Stdout:

```text
status: manifest_shape_passed
wrote markdown report to C:\Users\haolin6\Desktop\new project\reports\llamafactory_training_env_manifest_check_2026-05-08.md
wrote json report to C:\Users\haolin6\Desktop\new project\reports\llamafactory_training_env_manifest_check_2026-05-08.json

```

### parse_llamafactory_smoke_scripts

- Status: `passed`
- Return code: `0`
- Elapsed seconds: `0.31`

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
- Elapsed seconds: `6.73`

Command:

```powershell
.venv_full_ml_cleanroom\Scripts\python.exe scripts/verify_llamafactory_training_env.py --python C:\Users\haolin6\anaconda3\envs\llamafactory-train\python.exe --report-out "C:\Users\haolin6\Desktop\new project\reports\llamafactory_training_env_verify_2026-05-08.md" --json-out "C:\Users\haolin6\Desktop\new project\reports\llamafactory_training_env_verify_2026-05-08.json"
```

Stdout:

```text
status: PASS
import_ok: True
pip_check_ok: True
training_boundary: cpu_torch_import_only_training_smoke_not_verified
wrote markdown report to C:\Users\haolin6\Desktop\new project\reports\llamafactory_training_env_verify_2026-05-08.md
wrote json report to C:\Users\haolin6\Desktop\new project\reports\llamafactory_training_env_verify_2026-05-08.json

```

### llamafactory_training_cuda_readiness

- Status: `passed`
- Return code: `0`
- Elapsed seconds: `1.65`

Command:

```powershell
.venv_full_ml_cleanroom\Scripts\python.exe scripts/assess_training_cuda_readiness.py --python C:\Users\haolin6\anaconda3\envs\llamafactory-train\python.exe --report-out "C:\Users\haolin6\Desktop\new project\reports\llamafactory_training_cuda_readiness_2026-05-08.md" --json-out "C:\Users\haolin6\Desktop\new project\reports\llamafactory_training_cuda_readiness_2026-05-08.json"
```

Stdout:

```text
status: gpu_visible_but_torch_cpu_only
recommendation: Install a CUDA-enabled torch build in the dedicated env before claiming GPU training readiness.
wrote markdown report to C:\Users\haolin6\Desktop\new project\reports\llamafactory_training_cuda_readiness_2026-05-08.md
wrote json report to C:\Users\haolin6\Desktop\new project\reports\llamafactory_training_cuda_readiness_2026-05-08.json

```

### environment_manifest_consistency

- Status: `passed`
- Return code: `0`
- Elapsed seconds: `0.09`

Command:

```powershell
.venv_full_ml_cleanroom\Scripts\python.exe scripts/check_environment_manifest_consistency.py --json-out "C:\Users\haolin6\Desktop\new project\reports\environment_manifest_consistency_2026-05-08.json" --report-out "C:\Users\haolin6\Desktop\new project\reports\environment_manifest_consistency_2026-05-08.md"
```

Stdout:

```text
status: PASS
warnings:
- dedicated llamafactory-train env is import-clean but not CUDA-ready; keep using historical GPU smoke evidence as a separate claim.
- dedicated CUDA readiness is 'gpu_visible_but_torch_cpu_only'; do not claim dedicated clean-room CUDA reproduction.

```

### llamafactory_env_manifest_alignment

- Status: `passed`
- Return code: `0`
- Elapsed seconds: `1.59`

Command:

```powershell
.venv_full_ml_cleanroom\Scripts\python.exe scripts/check_llamafactory_env_manifest_alignment.py --manifest environment-llamafactory-train.yml --python C:\Users\haolin6\anaconda3\envs\llamafactory-train\python.exe --json-out "C:\Users\haolin6\Desktop\new project\reports\llamafactory_env_manifest_alignment_2026-05-08.json" --report-out "C:\Users\haolin6\Desktop\new project\reports\llamafactory_env_manifest_alignment_2026-05-08.md"
```

Stdout:

```text
status: PASS
alignment_status: known_cuda_torch_mismatch
warnings:
- Manifest declares CUDA PyTorch packages, but the selected env currently does not match those CUDA pins.
- Do not claim dedicated CUDA readiness until torch.cuda.is_available() is true.

```

### llamafactory_historical_gpu_env_manifest_alignment

- Status: `passed`
- Return code: `0`
- Elapsed seconds: `1.88`

Command:

```powershell
.venv_full_ml_cleanroom\Scripts\python.exe scripts/check_llamafactory_env_manifest_alignment.py --manifest environment-llamafactory-historical-gpu.yml --python C:\Users\haolin6\anaconda3\envs\new_project\python.exe --json-out "C:\Users\haolin6\Desktop\new project\reports\llamafactory_historical_gpu_env_manifest_alignment_2026-05-08.json" --report-out "C:\Users\haolin6\Desktop\new project\reports\llamafactory_historical_gpu_env_manifest_alignment_2026-05-08.md"
```

Stdout:

```text
status: PASS
alignment_status: aligned_cuda_target

```

### llamafactory_cuda_alignment_plan

- Status: `passed`
- Return code: `0`
- Elapsed seconds: `0.08`

Command:

```powershell
.venv_full_ml_cleanroom\Scripts\python.exe scripts/build_llamafactory_cuda_alignment_plan.py --manifest environment-llamafactory-train.yml --python C:\Users\haolin6\anaconda3\envs\llamafactory-train\python.exe --alignment-report "C:\Users\haolin6\Desktop\new project\reports\llamafactory_env_manifest_alignment_2026-05-08.json" --json-out "C:\Users\haolin6\Desktop\new project\reports\llamafactory_cuda_alignment_plan_2026-05-08.json" --report-out "C:\Users\haolin6\Desktop\new project\reports\llamafactory_cuda_alignment_plan_2026-05-08.md"
```

Stdout:

```text
status: READY_TO_ATTEMPT
current_alignment_status: known_cuda_torch_mismatch
wrote markdown report to C:\Users\haolin6\Desktop\new project\reports\llamafactory_cuda_alignment_plan_2026-05-08.md
wrote json report to C:\Users\haolin6\Desktop\new project\reports\llamafactory_cuda_alignment_plan_2026-05-08.json

```

### llamafactory_env_boundary_regression

- Status: `passed`
- Return code: `0`
- Elapsed seconds: `0.07`

Command:

```powershell
.venv_full_ml_cleanroom\Scripts\python.exe scripts/check_llamafactory_env_boundary_regression.py --json-out "C:\Users\haolin6\Desktop\new project\reports\llamafactory_env_boundary_regression_2026-05-08.json" --report-out "C:\Users\haolin6\Desktop\new project\reports\llamafactory_env_boundary_regression_2026-05-08.md"
```

Stdout:

```text
status: PASS
warnings:
- Dedicated env is import-clean but CPU-only; keep historical GPU evidence separate.

```

### llamafactory_gpu_smoke_evidence

- Status: `passed`
- Return code: `0`
- Elapsed seconds: `0.09`

Command:

```powershell
.venv_full_ml_cleanroom\Scripts\python.exe scripts/check_llamafactory_gpu_smoke_evidence.py --json-out "C:\Users\haolin6\Desktop\new project\reports\llamafactory_gpu_smoke_evidence_check_2026-05-08.json" --report-out "C:\Users\haolin6\Desktop\new project\reports\llamafactory_gpu_smoke_evidence_check_2026-05-08.md"
```

Stdout:

```text
status: PASS

```

### environment_reproducibility_claim_policy

- Status: `passed`
- Return code: `0`
- Elapsed seconds: `0.07`

Command:

```powershell
.venv_full_ml_cleanroom\Scripts\python.exe scripts/check_environment_reproducibility_claim_policy.py --json-out "C:\Users\haolin6\Desktop\new project\reports\environment_reproducibility_claim_policy_2026-05-08.json" --report-out "C:\Users\haolin6\Desktop\new project\reports\environment_reproducibility_claim_policy_2026-05-08.md"
```

Stdout:

```text
status: PASS
reproducibility_level: claim_safe_with_dedicated_cuda_boundary
warnings:
- Dedicated clean-room CUDA is not complete; use historical GPU smoke evidence for training claims.

```

### interview_demo_runner

- Status: `passed`
- Return code: `0`
- Elapsed seconds: `20.55`

Command:

```powershell
.venv_full_ml_cleanroom\Scripts\python.exe scripts/run_interview_demo.py --report-out "C:\Users\haolin6\Desktop\new project\reports\interview_demo_runner_2026-05-08.md" --json-out "C:\Users\haolin6\Desktop\new project\reports\interview_demo_runner_2026-05-08.json"
```

Stdout:

```text
running single_domain_medicare_chat...
running cross_domain_fallback_chat...
running domain_router_eval...
running paraphrase_boundary_eval...
wrote markdown report to C:\Users\haolin6\Desktop\new project\reports\interview_demo_runner_2026-05-08.md
wrote json report to C:\Users\haolin6\Desktop\new project\reports\interview_demo_runner_2026-05-08.json

```

### langchain_local_model_gate

- Status: `passed`
- Return code: `0`
- Elapsed seconds: `0.07`

Command:

```powershell
.venv_full_ml_cleanroom\Scripts\python.exe scripts/check_langchain_local_model_gate.py --json-out "C:\Users\haolin6\Desktop\new project\reports\langchain_local_model_gate_2026-05-08.json" --report-out "C:\Users\haolin6\Desktop\new project\reports\langchain_local_model_gate_2026-05-08.md"
```

Stdout:

```text
status: PASS
warnings:
- agent_dialogue_eval_v1_langchain_local_model: generic intro answers found; treat this bundle as path smoke only: ['agent_v1_001', 'agent_v1_002', 'agent_v1_006', 'agent_v1_007']

```

### manual_review_summary

- Status: `passed`
- Return code: `0`
- Elapsed seconds: `0.07`

Command:

```powershell
.venv_full_ml_cleanroom\Scripts\python.exe -m src.eval.summarize_manual_review --input-csv "C:\Users\haolin6\Desktop\new project\reports\manual_quality_review_pack_v1.csv" --report-out "C:\Users\haolin6\Desktop\new project\reports\manual_quality_review_summary_v1.md" --json-out "C:\Users\haolin6\Desktop\new project\reports\manual_quality_review_summary_v1.json"
```

Stdout:

```text
status: manual_gate_passed
fully_scored_rows: 48
wrote markdown report to C:\Users\haolin6\Desktop\new project\reports\manual_quality_review_summary_v1.md
wrote json report to C:\Users\haolin6\Desktop\new project\reports\manual_quality_review_summary_v1.json

```

### manual_review_validation

- Status: `passed`
- Return code: `0`
- Elapsed seconds: `0.07`

Command:

```powershell
.venv_full_ml_cleanroom\Scripts\python.exe -m src.eval.validate_manual_review --input-csv "C:\Users\haolin6\Desktop\new project\reports\manual_quality_review_pack_v1.csv" --report-out "C:\Users\haolin6\Desktop\new project\reports\manual_quality_review_validation_v1.md" --json-out "C:\Users\haolin6\Desktop\new project\reports\manual_quality_review_validation_v1.json" --fail-on-invalid-shape
```

Stdout:

```text
status: complete_valid_review_values
fully_valid_rows: 48
rows_with_invalid_values: 0
wrote markdown report to C:\Users\haolin6\Desktop\new project\reports\manual_quality_review_validation_v1.md
wrote json report to C:\Users\haolin6\Desktop\new project\reports\manual_quality_review_validation_v1.json

```

### manual_review_pack_source_consistency

- Status: `passed`
- Return code: `0`
- Elapsed seconds: `0.07`

Command:

```powershell
.venv_full_ml_cleanroom\Scripts\python.exe scripts/check_manual_review_pack_sources.py --input-csv "C:\Users\haolin6\Desktop\new project\reports\manual_quality_review_pack_v1.csv" --json-out "C:\Users\haolin6\Desktop\new project\reports\manual_quality_review_pack_source_consistency_v1.json"
```

Stdout:

```text
status: PASS
rows: 48
mismatch_count: 0

```

### manual_review_full48_provenance_check

- Status: `passed`
- Return code: `0`
- Elapsed seconds: `0.07`

Command:

```powershell
.venv_full_ml_cleanroom\Scripts\python.exe scripts/check_manual_review_provenance.py --input-csv "C:\Users\haolin6\Desktop\new project\reports\manual_quality_review_pack_v1.csv" --validation-json "C:\Users\haolin6\Desktop\new project\reports\manual_quality_review_validation_v1.json" --summary-json "C:\Users\haolin6\Desktop\new project\reports\manual_quality_review_summary_v1.json" --expected-provenance assistant_assisted_source_check_2026-05-08 --json-out "C:\Users\haolin6\Desktop\new project\reports\manual_quality_review_full48_provenance_check_v1.json"
```

Stdout:

```text
status: PASS
reviewed_rows: 48
rows_with_provenance: 48

```

### manual_review_preservation_check

- Status: `passed`
- Return code: `0`
- Elapsed seconds: `0.50`

Command:

```powershell
.venv_full_ml_cleanroom\Scripts\python.exe scripts/check_manual_review_preservation.py --json-out "C:\Users\haolin6\Desktop\new project\reports\manual_quality_review_preservation_check_v1.json"
```

Stdout:

```text
status: PASS

```

### manual_review_sample10

- Status: `passed`
- Return code: `0`
- Elapsed seconds: `0.07`

Command:

```powershell
.venv_full_ml_cleanroom\Scripts\python.exe -m src.eval.build_manual_review_subset --input-csv "C:\Users\haolin6\Desktop\new project\reports\manual_quality_review_pack_v1.csv" --output-csv "C:\Users\haolin6\Desktop\new project\reports\manual_quality_review_sample10_v1.csv" --report-out "C:\Users\haolin6\Desktop\new project\reports\manual_quality_review_sample10_v1.md" --max-rows 10
```

Stdout:

```text
selected_rows: 10
preserved_review_rows: 10
wrote csv to C:\Users\haolin6\Desktop\new project\reports\manual_quality_review_sample10_v1.csv
wrote report to C:\Users\haolin6\Desktop\new project\reports\manual_quality_review_sample10_v1.md

```

### manual_review_sample10_cli_list

- Status: `passed`
- Return code: `0`
- Elapsed seconds: `0.07`

Command:

```powershell
.venv_full_ml_cleanroom\Scripts\python.exe -m src.eval.manual_review_cli --input-csv "C:\Users\haolin6\Desktop\new project\reports\manual_quality_review_sample10_v1.csv" --list
```

Stdout:

```text
case_id,status,expected_domain,predicted_domain,expected_clarification,predicted_clarification
local_quality_v1_001,filled,studentaid,studentaid,False,False
local_quality_v1_003,filled,studentaid,studentaid,True,True
local_quality_v1_004,filled,ssa,ssa,False,False
local_quality_v1_006,filled,irs,irs,False,False
local_quality_v1_008,filled,medicare,medicare,False,False
boundary_para_v1_001,filled,fallback,fallback,True,True
boundary_para_v1_003,filled,fallback,fallback,True,True
boundary_para_v1_011,filled,fallback,fallback,True,True
boundary_para_v1_014,filled,fallback,fallback,True,True
boundary_para_v1_012,filled,medicare,medicare,False,False

```

### manual_review_sample10_summary

- Status: `passed`
- Return code: `0`
- Elapsed seconds: `0.07`

Command:

```powershell
.venv_full_ml_cleanroom\Scripts\python.exe -m src.eval.summarize_manual_review --input-csv "C:\Users\haolin6\Desktop\new project\reports\manual_quality_review_sample10_v1.csv" --report-out "C:\Users\haolin6\Desktop\new project\reports\manual_quality_review_sample10_summary_v1.md" --json-out "C:\Users\haolin6\Desktop\new project\reports\manual_quality_review_sample10_summary_v1.json"
```

Stdout:

```text
status: manual_gate_passed
fully_scored_rows: 10
wrote markdown report to C:\Users\haolin6\Desktop\new project\reports\manual_quality_review_sample10_summary_v1.md
wrote json report to C:\Users\haolin6\Desktop\new project\reports\manual_quality_review_sample10_summary_v1.json

```

### manual_review_sample10_validation

- Status: `passed`
- Return code: `0`
- Elapsed seconds: `0.07`

Command:

```powershell
.venv_full_ml_cleanroom\Scripts\python.exe -m src.eval.validate_manual_review --input-csv "C:\Users\haolin6\Desktop\new project\reports\manual_quality_review_sample10_v1.csv" --report-out "C:\Users\haolin6\Desktop\new project\reports\manual_quality_review_sample10_validation_v1.md" --json-out "C:\Users\haolin6\Desktop\new project\reports\manual_quality_review_sample10_validation_v1.json"
```

Stdout:

```text
status: complete_valid_review_values
fully_valid_rows: 10
rows_with_invalid_values: 0
wrote markdown report to C:\Users\haolin6\Desktop\new project\reports\manual_quality_review_sample10_validation_v1.md
wrote json report to C:\Users\haolin6\Desktop\new project\reports\manual_quality_review_sample10_validation_v1.json

```

### manual_review_sample10_provenance_check

- Status: `passed`
- Return code: `0`
- Elapsed seconds: `0.07`

Command:

```powershell
.venv_full_ml_cleanroom\Scripts\python.exe scripts/check_manual_review_provenance.py --input-csv "C:\Users\haolin6\Desktop\new project\reports\manual_quality_review_sample10_v1.csv" --validation-json "C:\Users\haolin6\Desktop\new project\reports\manual_quality_review_sample10_validation_v1.json" --summary-json "C:\Users\haolin6\Desktop\new project\reports\manual_quality_review_sample10_summary_v1.json" --expected-provenance assistant_assisted_source_check_2026-05-08 --json-out "C:\Users\haolin6\Desktop\new project\reports\manual_quality_review_sample10_provenance_check_v1.json"
```

Stdout:

```text
status: PASS
reviewed_rows: 10
rows_with_provenance: 10

```

### manual_review_sample10_subset_consistency

- Status: `passed`
- Return code: `0`
- Elapsed seconds: `0.06`

Command:

```powershell
.venv_full_ml_cleanroom\Scripts\python.exe scripts/check_manual_review_subset_consistency.py --full-csv "C:\Users\haolin6\Desktop\new project\reports\manual_quality_review_pack_v1.csv" --subset-csv "C:\Users\haolin6\Desktop\new project\reports\manual_quality_review_sample10_v1.csv" --json-out "C:\Users\haolin6\Desktop\new project\reports\manual_quality_review_sample10_subset_consistency_v1.json"
```

Stdout:

```text
status: PASS
full_rows: 48
subset_rows: 10
mismatch_count: 0

```

### manual_review_sample10_form

- Status: `passed`
- Return code: `0`
- Elapsed seconds: `0.06`

Command:

```powershell
.venv_full_ml_cleanroom\Scripts\python.exe -m src.eval.build_manual_review_form --input-csv "C:\Users\haolin6\Desktop\new project\reports\manual_quality_review_sample10_v1.csv" --report-out "C:\Users\haolin6\Desktop\new project\reports\manual_quality_review_sample10_form_v1.md"
```

Stdout:

```text
cases: 10
wrote review form to C:\Users\haolin6\Desktop\new project\reports\manual_quality_review_sample10_form_v1.md

```

### project_claim_gates

- Status: `passed`
- Return code: `0`
- Elapsed seconds: `0.07`

Command:

```powershell
.venv_full_ml_cleanroom\Scripts\python.exe scripts/check_project_claim_gates.py --reports-dir "C:\Users\haolin6\Desktop\new project\reports" --json-out "C:\Users\haolin6\Desktop\new project\reports\project_claim_gates_2026-05-08.json"
```

Stdout:

```text
status: PASS
warnings:
- full manual review is assistant-assisted source-check, not independent human expert review

```

### document_claim_staleness

- Status: `passed`
- Return code: `0`
- Elapsed seconds: `0.08`

Command:

```powershell
.venv_full_ml_cleanroom\Scripts\python.exe scripts/check_document_claim_staleness.py --json-out "C:\Users\haolin6\Desktop\new project\reports\document_claim_staleness_2026-05-08.json" --report-out "C:\Users\haolin6\Desktop\new project\reports\document_claim_staleness_2026-05-08.md"
```

Stdout:

```text
status: SYNCED
finding_count: 0
wrote markdown report to C:\Users\haolin6\Desktop\new project\reports\document_claim_staleness_2026-05-08.md
wrote json report to C:\Users\haolin6\Desktop\new project\reports\document_claim_staleness_2026-05-08.json

```

### goal_completion_audit

- Status: `passed`
- Return code: `0`
- Elapsed seconds: `0.08`

Command:

```powershell
.venv_full_ml_cleanroom\Scripts\python.exe scripts/build_goal_completion_audit.py --json-out "C:\Users\haolin6\Desktop\new project\reports\goal_completion_audit_2026-05-08.json" --report-out "C:\Users\haolin6\Desktop\new project\reports\goal_completion_audit_2026-05-08.md"
```

Stdout:

```text
overall_status: COMPLETE
open_gaps: 0
wrote markdown report to C:\Users\haolin6\Desktop\new project\reports\goal_completion_audit_2026-05-08.md
wrote json report to C:\Users\haolin6\Desktop\new project\reports\goal_completion_audit_2026-05-08.json

```

### goal_gap_classification

- Status: `passed`
- Return code: `0`
- Elapsed seconds: `0.07`

Command:

```powershell
.venv_full_ml_cleanroom\Scripts\python.exe scripts/check_goal_gap_classification.py --audit "C:\Users\haolin6\Desktop\new project\reports\goal_completion_audit_2026-05-08.json" --json-out "C:\Users\haolin6\Desktop\new project\reports\goal_gap_classification_2026-05-08.json" --report-out "C:\Users\haolin6\Desktop\new project\reports\goal_gap_classification_2026-05-08.md"
```

Stdout:

```text
status: PASS
remaining_work_class: none_goal_complete
open_gap_count: 0

```

### project_artifact_manifest

- Status: `passed`
- Return code: `0`
- Elapsed seconds: `0.18`

Command:

```powershell
.venv_full_ml_cleanroom\Scripts\python.exe scripts/build_project_artifact_manifest.py --root "C:\Users\haolin6\Desktop\new project" --json-out "C:\Users\haolin6\Desktop\new project\reports\project_artifact_manifest_2026-05-08.json"
```

Stdout:

```text
file_count: 150
wrote json manifest to C:\Users\haolin6\Desktop\new project\reports\project_artifact_manifest_2026-05-08.json

```

### project_artifact_manifest_check

- Status: `passed`
- Return code: `0`
- Elapsed seconds: `0.07`

Command:

```powershell
.venv_full_ml_cleanroom\Scripts\python.exe scripts/check_project_artifact_manifest.py --manifest "C:\Users\haolin6\Desktop\new project\reports\project_artifact_manifest_2026-05-08.json" --json-out "C:\Users\haolin6\Desktop\new project\reports\project_artifact_manifest_check_2026-05-08.json"
```

Stdout:

```text
status: PASS
manifest_file_count: 150
required_file_count: 55

```

## Heavy Boundaries

| Item | Status | Reason |
| --- | --- | --- |
| `LlamaFactory dedicated clean-room CUDA reproduction` | `not_run_heavy_boundary` | Historical GPU smoke passed, but dedicated llamafactory-train is checked separately and still must show CUDA torch plus a smallest SFT smoke before claiming clean-room CUDA reproduction. |
| `Fresh conda environment creation on another machine` | `not_run_heavy_boundary` | Current clean-room evidence is workspace venv based and machine-specific. |

## Claim Boundary

Can claim:

- A project-level non-heavy verification runner exists and completed successfully.
- The runner checks compile, full-ML preflight, interview demo, and manual-review summary paths.
- Runtime, full-ML, dedicated training manifest, and historical GPU training-env claims are checked as separate environment tracks.
- LangChain local-model evidence is checked with a path-smoke versus quality-eval boundary.

Cannot claim from this runner:

- Independent human expert review labels.
- LlamaFactory dedicated clean-room CUDA reproduction.
- Production-grade deployment or cross-machine CUDA reproducibility.
