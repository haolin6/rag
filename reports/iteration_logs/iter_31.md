# Iteration 31：LlamaFactory CUDA Readiness Assessment

## 1. 本轮目标

本轮推进 P2 缺口：LlamaFactory SFT/DPO clean-room training 未运行。

目标不是安装 CUDA torch，也不是运行训练，而是把“当前能不能合理跑 GPU smoke”从猜测变成证据。

## 2. 为什么这一轮值得先做

上一轮已经创建并验证 dedicated `llamafactory-train` 环境，但报告显示 `torch 2.11.0+cpu`。如果直接运行 SFT smoke，可能会在 CPU 上尝试加载 4B 模型，时间和内存风险都很高。

因此本轮先检查：

- 本机是否能看到 NVIDIA GPU。
- dedicated env 的 torch 是否能使用 CUDA。
- 下一步应该装 CUDA torch，还是接受 CPU-only smoke 风险。

## 3. 本轮调整了什么

- 新增 `scripts/assess_training_cuda_readiness.py`
- 生成 `reports/llamafactory_training_cuda_readiness_2026-05-05.md`
- 生成 `reports/llamafactory_training_cuda_readiness_2026-05-05.json`
- 更新 `scripts/run_project_verification.py`
- 更新 `docs/llamafactory_training_smoke_plan.md`
- 更新 `docs/verification_matrix.md`
- 更新 `docs/interview_gap_backlog.md`
- 更新 `docs/project_handbook.md`
- 更新 `docs/project_completion_audit.md`
- 更新 `README.md`
- 更新 `reports/interview/README.md`

## 4. 运行命令

```powershell
.venv_full_ml_cleanroom\Scripts\python.exe scripts\assess_training_cuda_readiness.py --report-out reports\llamafactory_training_cuda_readiness_2026-05-05.md --json-out reports\llamafactory_training_cuda_readiness_2026-05-05.json
```

输出：

- `status: gpu_visible_but_torch_cpu_only`
- `recommendation: Install a CUDA-enabled torch build in the dedicated env before claiming GPU training readiness.`

关键事实：

- `nvidia-smi` 可见 `NVIDIA GeForce RTX 5080 ...`
- NVIDIA driver version: `592.01`
- NVIDIA reported CUDA version: `13.1`
- training env torch: `2.11.0+cpu`
- `torch_cuda_available = False`

## 5. 这一步对应的学习/面试要点

- 看到 GPU 不等于 PyTorch 能用 GPU。
- 环境验证要拆成 driver visibility、torch CUDA build、CUDA availability、training smoke 四层。
- 当前可以 claim：本机 NVIDIA GPU 可见，dedicated env 可导入训练包。
- 当前不能 claim：GPU training readiness 或 SFT/DPO smoke 已完成。

## 6. 还差什么

- 如果要做 GPU smoke，需要先安装 CUDA-enabled torch build。
- 如果接受 CPU-only smoke，需要明确它可能慢且不代表 GPU 训练可用。
- 仍需要运行 `.\scripts\run_doc2dial_smoke_sft.ps1`。
- SFT smoke 成功后才考虑 DPO smoke。
- 人工质量审查 sample10 仍未填写。

## 7. 自审结论

本轮关闭的是“CUDA readiness 不清楚”的问题。

本轮没有关闭“GPU training readiness 已验证”或“SFT smoke 已运行”的问题。验证矩阵中 CUDA readiness 应保持 `partial`，training smoke 继续保持未完成。
