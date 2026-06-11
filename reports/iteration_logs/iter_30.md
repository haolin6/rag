# Iteration 30：LlamaFactory Dedicated Training Env Verification

## 1. 本轮目标

本轮推进 P2 缺口：LlamaFactory Python 3.11/3.12 clean training env 未建立。

目标是创建并验证 dedicated `llamafactory-train` 环境的 import-level 可用性，不直接 claim SFT/DPO smoke 已完成。

## 2. 为什么这一轮值得先做

前几轮已经完成 preflight、manifest、smoke plan 和 smoke script 标准化，但 training env 本身还没有真实创建并验证。只停留在 manifest 会让“环境可复现”证据不够硬。

本轮真正执行了环境创建和依赖安装，但保留清晰边界：当前验证只到 Python 3.11、核心包 import、CLI presence 和 `pip check`。

## 3. 本轮调整了什么

- 执行 `conda env create -f environment-llamafactory-train.yml`
- 处理第一次超时后留下的半成品环境
- 重试 `pip install -e repos\LlamaFactory`
- 新增 `scripts/verify_llamafactory_training_env.py`
- 生成 `reports/llamafactory_training_env_verify_2026-05-05.md`
- 生成 `reports/llamafactory_training_env_verify_2026-05-05.json`
- 更新 `scripts/run_project_verification.py`
- 更新 `docs/llamafactory_training_env_decision.md`
- 更新 `docs/llamafactory_training_smoke_plan.md`
- 更新 `docs/verification_matrix.md`
- 更新 `docs/interview_gap_backlog.md`
- 更新 `docs/project_handbook.md`
- 更新 `docs/project_completion_audit.md`
- 更新 `README.md`
- 更新 `reports/interview/README.md`

## 4. 运行命令

创建环境：

```powershell
conda env create -f environment-llamafactory-train.yml
```

结果：命令超时，但创建了 `C:\Users\haolin6\anaconda3\envs\llamafactory-train\python.exe`。

第一次安装 LlamaFactory：

```powershell
& "$env:USERPROFILE\anaconda3\envs\llamafactory-train\python.exe" -m pip install -e repos\LlamaFactory
```

结果：下载 `torch-2.11.0` 时出现 `IncompleteRead`，未完成。

重试安装：

```powershell
& "$env:USERPROFILE\anaconda3\envs\llamafactory-train\python.exe" -m pip install -e repos\LlamaFactory --retries 10 --timeout 120 --progress-bar off
```

结果：安装完成。

正式验证：

```powershell
.venv_full_ml_cleanroom\Scripts\python.exe scripts\verify_llamafactory_training_env.py --report-out reports\llamafactory_training_env_verify_2026-05-05.md --json-out reports\llamafactory_training_env_verify_2026-05-05.json
```

输出：

- `status: PASS`
- `import_ok: True`
- `pip_check_ok: True`
- `training_boundary: cpu_torch_import_only_training_smoke_not_verified`

## 5. 这一步对应的学习/面试要点

- 环境复现要区分 manifest、env creation、package import、CLI presence、pip check、training smoke。
- 这一步可以讲 dedicated LlamaFactory env 已创建并通过 import/pip check。
- 不能讲 GPU training readiness，因为当前 `torch_cuda_available = False`。
- 不能讲 SFT/DPO smoke 已完成，因为训练脚本尚未执行。

## 6. 还差什么

- 需要决定是否接受 CPU-only smoke 风险，或是否改装 CUDA torch。
- 需要运行 `.\scripts\run_doc2dial_smoke_sft.ps1`。
- SFT smoke 成功后，才考虑运行 `.\scripts\run_preference_dpo_smoke.ps1`。
- 人工质量审查 sample10 仍未填写。
- 跨机器 conda/CUDA 复现仍未验证。

## 7. 自审结论

本轮关闭的是“dedicated LlamaFactory training env 未建立”的缺口。

本轮没有关闭“LlamaFactory SFT/DPO clean-room training 已完成”的缺口。验证矩阵中 training env 可以升为 `verified`，training smoke 必须继续保持 `partial/unverified`。
