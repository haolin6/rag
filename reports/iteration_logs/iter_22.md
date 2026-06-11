# Iteration 22：LlamaFactory Training Env Decision

## 1. 本轮目标

本轮选择 backlog 中的 P2 缺口：LlamaFactory Python 3.11+ clean training env 是否值得建立。

目标不是创建环境或安装依赖，而是评估当前本机可用解释器、conda 状态和环境选择风险，形成训练环境决策。

## 2. 为什么这一轮值得先做

LlamaFactory preflight 已经证明当前 `.venv_full_ml_cleanroom` 不满足 upstream training spec，但还没有回答：

- 本机是否有 Python 3.11+？
- 能不能直接用 base Anaconda？
- 能不能复用 full-ML venv？
- conda 在当前 Codex sandbox 里是否可用于 env management？

这些问题必须先回答，才能决定是否进入重型训练复现。

## 3. 本轮调整了什么

- 新增 `scripts/assess_training_env_options.py`
- 新增 `docs/llamafactory_training_env_decision.md`
- 生成 `reports/llamafactory_training_env_options_2026-05-05.md`
- 生成 `reports/llamafactory_training_env_options_2026-05-05.json`
- 更新 `scripts/run_project_verification.py`，把 training env options assessment 纳入项目级 runner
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
.venv_full_ml_cleanroom\Scripts\python.exe scripts\assess_training_env_options.py --report-out reports\llamafactory_training_env_options_2026-05-05.md --json-out reports\llamafactory_training_env_options_2026-05-05.json
```

输出：

- `recommendation: create_dedicated_py311_or_py312_training_env`

随后重新运行项目级验证：

```powershell
.venv_full_ml_cleanroom\Scripts\python.exe scripts\run_project_verification.py --report-out reports\project_verification_runner_2026-05-05.md --json-out reports\project_verification_runner_2026-05-05.json
```

输出：

- `overall_status: passed`
- `llamafactory_training_env_recommendation = create_dedicated_py311_or_py312_training_env`

## 5. 关键发现

- `py` launcher 不存在。
- base Anaconda Python 是 `3.13.5`，满足 LlamaFactory 的 `>=3.11.0` Python 要求。
- base Anaconda Python 缺少 `datasets / accelerate / peft / trl` 等训练依赖，不应被污染成项目训练环境。
- `.venv_full_ml_cleanroom` 和 `minimind` 都是 Python `3.10.19`，不满足 LlamaFactory upstream Python spec。
- `conda --version` 可用。
- `conda env list` 与 `conda --no-plugins env list` 在当前 Codex sandbox 内触发 Windows permission / conda info 构造错误，因此不能把“conda env management 已验证”作为当前 claim。

## 6. 这一步对应的学习/面试要点

- 训练复现不只是“有 Python 能跑”，还要考虑是否污染 base、是否满足 upstream spec、是否可追溯。
- 当前合理决策是：如果训练级复现真的有面试收益，单独建 Python 3.11/3.12 LlamaFactory training env，再跑最小 SFT smoke。
- 当前不应为了追求“完整”而在 base 或 Python 3.10 full-ML venv 里硬装训练依赖。

## 7. 还差什么

- 尚未创建 Python 3.11/3.12 LlamaFactory training env。
- 尚未运行 LlamaFactory 最小 SFT smoke。
- 尚未运行 DPO smoke。
- 人工 review labels 仍未填写。

## 8. 自审结论

本轮关闭了“是否值得建立 LlamaFactory clean training env”的决策缺口，结论是：值得的前提是训练复现对面试收益足够高，但必须用独立 Python 3.11/3.12 环境。

它没有关闭“training env 已建立”或“训练已运行”的缺口。
