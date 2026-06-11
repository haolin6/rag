# Iteration 23：LlamaFactory Training Env Manifest And Smoke Plan

## 1. 本轮目标

本轮继续推进 LlamaFactory training env 缺口：把“推荐独立 Python 3.11/3.12 env”的决策落成可审计 manifest 和 smoke plan。

目标不是创建环境或运行训练，而是让下一步训练级复现有明确、可检查的入口。

## 2. 为什么这一轮值得先做

如果只有口头决策，后续仍然容易出现两个问题：

- 误把 base Anaconda 或 Python 3.10 full-ML venv 拿来硬装依赖。
- 直接跑 DPO 或 full SFT，而不是先跑最小 SFT smoke。

本轮把这两个风险收敛到 manifest 和 plan。

## 3. 本轮调整了什么

- 新增 `environment-llamafactory-train.yml`
- 新增 `docs/llamafactory_training_smoke_plan.md`
- 新增 `scripts/validate_training_env_manifest.py`
- 生成 `reports/llamafactory_training_env_manifest_check_2026-05-05.md`
- 生成 `reports/llamafactory_training_env_manifest_check_2026-05-05.json`
- 更新 `scripts/run_project_verification.py`，把 manifest check 纳入项目级 runner
- 重新生成 `reports/project_verification_runner_2026-05-05.md`
- 重新生成 `reports/project_verification_runner_2026-05-05.json`
- 更新 `docs/environment_reproducibility.md`
- 更新 `docs/verification_matrix.md`
- 更新 `docs/interview_gap_backlog.md`
- 更新 `docs/project_handbook.md`
- 更新 `docs/project_completion_audit.md`
- 更新 `README.md`
- 更新 `reports/interview/README.md`
- 更新 `reports/interview/面试Q&A.md`

## 4. 运行命令

```powershell
.venv_full_ml_cleanroom\Scripts\python.exe scripts\validate_training_env_manifest.py --manifest environment-llamafactory-train.yml --report-out reports\llamafactory_training_env_manifest_check_2026-05-05.md --json-out reports\llamafactory_training_env_manifest_check_2026-05-05.json
```

输出：

- `status: manifest_shape_passed`

随后重新运行项目级验证：

```powershell
.venv_full_ml_cleanroom\Scripts\python.exe scripts\run_project_verification.py --report-out reports\project_verification_runner_2026-05-05.md --json-out reports\project_verification_runner_2026-05-05.json
```

输出：

- `overall_status: passed`
- `llamafactory_training_env_manifest_status = manifest_shape_passed`

## 5. 这一步对应的学习/面试要点

- 训练环境复现要先有 manifest，再谈安装和训练。
- manifest check 只证明配置形状正确，不证明环境创建成功。
- 最小 smoke 顺序应该是 SFT smoke，再考虑 DPO smoke。

## 6. 还差什么

- `environment-llamafactory-train.yml` 尚未被 `conda env create` 执行。
- LlamaFactory SFT smoke 尚未运行。
- LlamaFactory DPO smoke 尚未运行。
- 人工 review labels 仍未填写。

## 7. 自审结论

本轮关闭的是“训练环境 manifest 和 smoke plan 缺失”，没有关闭“training env 已建立”或“training smoke 已通过”。

验证矩阵必须继续把 LlamaFactory training env / training run 相关 claim 保持为 partial 或 unverified。
