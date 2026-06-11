# Iteration 32: Historical GPU LlamaFactory Smoke

## 本轮目标

本轮选择的缺口是：LlamaFactory SFT/DPO smoke 还没有形成当前可追溯的训练级证据。

用户指出历史训练本来就是 GPU，这是正确的。前一轮的问题不是硬件不可用，而是新建 `llamafactory-train` 环境安装成了 `torch 2.11.0+cpu`。因此本轮策略改为优先使用历史 GPU 环境恢复训练证据，同时保留 clean-room CUDA 复现为独立缺口。

## 这一步改了什么

- 将 `scripts/run_doc2dial_smoke_sft.ps1` 默认 Python 切到 `C:\Users\haolin6\anaconda3\envs\new_project\python.exe`。
- 将 `scripts/run_preference_dpo_smoke.ps1` 默认 Python 切到同一个历史 GPU 环境。
- 更新 `scripts/verify_llamafactory_training_env.py` 和 `scripts/assess_training_cuda_readiness.py`，默认检查历史 GPU 环境，并支持 LlamaFactory source import。
- 修复 PowerShell smoke 脚本对 LlamaFactory stderr 日志的处理，避免正常日志被误判为失败。
- 生成当前训练级证据报告：`reports/llamafactory_gpu_smoke_2026-05-06.md`。

## 验证结果

环境验证：

```powershell
C:\Users\haolin6\anaconda3\envs\minimind\python.exe scripts\verify_llamafactory_training_env.py --report-out reports\llamafactory_training_env_verify_2026-05-06.md --json-out reports\llamafactory_training_env_verify_2026-05-06.json
C:\Users\haolin6\anaconda3\envs\minimind\python.exe scripts\assess_training_cuda_readiness.py --report-out reports\llamafactory_training_cuda_readiness_2026-05-06.md --json-out reports\llamafactory_training_cuda_readiness_2026-05-06.json
```

结果：

- training env verification: `PASS`
- CUDA readiness: `cuda_ready_for_smoke`
- torch: `2.10.0+cu130`
- `torch_cuda_available = True`

训练 smoke：

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File scripts\run_doc2dial_smoke_sft.ps1
powershell.exe -NoProfile -ExecutionPolicy Bypass -File scripts\run_preference_dpo_smoke.ps1
```

结果：

- SFT smoke: `pass`, `device: cuda:0`, `train_runtime = 5.2795`, `eval_loss = 5.8964`
- DPO smoke: `pass`, `device: cuda:0`, `train_runtime = 4.5583`, `eval_loss = 0.7172`, `eval_rewards/accuracies = 0.5`

## 距离面试要求还差什么

- 人工质量审查仍未填写：`manual_review_sample10_validation_status = incomplete_no_review_values`。
- `llamafactory-train` dedicated clean-room 环境仍是 CPU torch，不能 claim clean-room CUDA reproduction。
- 跨机器 conda/CUDA 一键复现仍未验证。
- 当前 SFT/DPO 是 smoke 级训练证据，不等于完整训练质量证明。

## 面试要点

- 可以讲：历史 GPU 环境已经重新跑通 SFT 和 DPO smoke，证明训练链路不是只停留在文档和旧日志。
- 可以讲：我把“训练能跑”和“环境能 clean-room 复现”拆成两个 claim，分别给证据和边界。
- 不要讲：dedicated clean-room env 已经 GPU-ready。
- 不要讲：这两个 smoke 等于完整 SFT/DPO 训练质量实验。

## 自审结论

本轮有效关闭了“当前没有训练级 smoke 证据”的缺口。保留的关键边界是：这是历史 GPU 环境复用，不是新环境 CUDA 复现；clean-room reproducibility 仍然需要后续处理。
