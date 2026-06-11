# Iteration 20：LlamaFactory Clean-Room Training Preflight

## 1. 本轮目标

本轮选择 backlog 中的 P2 缺口：完整 LlamaFactory 端到端训练 clean-room 复现评估未执行。

目标不是运行 SFT/DPO 训练，而是先做 training-readiness preflight，明确当前资产、配置、数据、import 和环境 spec 状态。

## 2. 为什么这一轮值得先做

此前验证矩阵中只说明“LlamaFactory 端到端训练未 clean-room 跑完”，但缺少更细的诊断：

- 是训练配置缺失？
- 是数据缺失？
- 是模型权重缺失？
- 是环境版本不匹配？
- 还是只是没有运行 heavy training？

本轮 preflight 用结构化报告把这些问题拆开，避免面试中把“没跑训练”讲得过于模糊。

## 3. 本轮调整了什么

- 新增 `scripts/assess_llamafactory_cleanroom.py`
- 生成 `reports/llamafactory_cleanroom_preflight_2026-05-05.md`
- 生成 `reports/llamafactory_cleanroom_preflight_2026-05-05.json`
- 更新 `scripts/run_project_verification.py`，把 LlamaFactory preflight 纳入项目级验证 runner
- 重新生成 `reports/project_verification_runner_2026-05-05.md`
- 重新生成 `reports/project_verification_runner_2026-05-05.json`
- 更新 `docs/environment_reproducibility.md`
- 更新 `docs/verification_matrix.md`
- 更新 `docs/interview_gap_backlog.md`
- 更新 `docs/project_handbook.md`
- 更新 `README.md`
- 更新 `reports/interview/README.md`
- 更新 `reports/interview/面试Q&A.md`

## 4. 运行命令

```powershell
.venv_full_ml_cleanroom\Scripts\python.exe scripts\assess_llamafactory_cleanroom.py --report-out reports\llamafactory_cleanroom_preflight_2026-05-05.md --json-out reports\llamafactory_cleanroom_preflight_2026-05-05.json
```

输出：

- `readiness: structural_assets_ready_but_environment_spec_mismatch`
- `end_to_end_training_status: not_run_heavy_boundary`

随后重新运行项目级验证：

```powershell
.venv_full_ml_cleanroom\Scripts\python.exe scripts\run_project_verification.py --report-out reports\project_verification_runner_2026-05-05.md --json-out reports\project_verification_runner_2026-05-05.json
```

输出：

- `overall_status: passed`
- `llamafactory_readiness = structural_assets_ready_but_environment_spec_mismatch`
- `llamafactory_end_to_end_training_status = not_run_heavy_boundary`

## 5. 关键发现

资产层面是 ready：

- `repos/LlamaFactory/pyproject.toml` 存在。
- 12 个 `configs/llamafactory/*.yaml` 均可解析。
- 对应 dataset 均能从 `data/llamafactory/dataset_info.json` 解析到真实 JSONL 文件。
- `models/Qwen3-4B-Instruct-2507` 存在。
- 历史输出目录 `saves/qwen3-4b/*` 存在。
- 当前 Python 可以在加入 `repos/LlamaFactory/src` 后导入 `llamafactory.cli`。

环境层面不满足 upstream training spec：

- LlamaFactory `pyproject.toml` 要求 `Python >= 3.11.0`
- 当前 `.venv_full_ml_cleanroom` 是 Python 3.10
- `accelerate = 1.12.0` 不满足 `<=1.11.0`
- `peft = 0.7.1` 不满足 `>=0.18.0`
- `trl = 0.13.0` 不满足 `>=0.18.0`

因此当前状态不是“训练资产缺失”，而是“资产齐全，但训练 clean-room 环境需要单独按 LlamaFactory upstream spec 重建”。

## 6. 这一步对应的学习/面试要点

- 一个项目可以同时有本地历史训练证据和未完成的 clean-room 训练复现边界。
- LlamaFactory 是 vendored 上游仓库，训练复现不能只看根目录 `requirements.txt`，还要看上游 `pyproject.toml`。
- preflight 不是 training run；它能定位 blocker，但不能替代端到端训练。

## 7. 还差什么

- 仍未运行 LlamaFactory 端到端 SFT/DPO clean-room training。
- 如果要继续推进，需要创建 Python 3.11+ 环境并安装满足 LlamaFactory spec 的依赖。
- 仍需要人工填写 review pack。
- 跨机器 conda 复现仍未验证。

## 8. 自审结论

本轮关闭了“LlamaFactory training clean-room 完全未评估”的模糊缺口，但没有关闭“端到端训练已复现”的缺口。

验证矩阵应写成：`LlamaFactory clean-room training preflight = partial`，而不是 `verified training reproduction`。
