# Iteration 33: GPU Smoke Evidence In Interview Demo

## 本轮目标

本轮选择 backlog 中的缺口：把 2026-05-06 LlamaFactory GPU smoke 结果纳入面试 Q&A 和 5 分钟演示脚本。

选择理由：上一轮已经跑通 SFT/DPO GPU smoke，但如果现场演示脚本还只讲旧的训练指标和 routed-agent，就会浪费新的训练级证据，也容易让面试官误以为 LlamaFactory 仍停留在 preflight。

## 这一步改了什么

- 更新 `reports/interview/5分钟现场演示脚本.md`，把演示目标从三件事改成四件事。
- 新增 1:20 - 1:55 的 LlamaFactory GPU smoke 证据段。
- 在 2 分钟压缩版演示中加入 `reports/llamafactory_gpu_smoke_2026-05-06.md`。
- 在现场风险表中加入 clean-room CUDA 追问的标准防守。
- 更新 `docs/interview_gap_backlog.md`，把“同步 GPU smoke 到 Q&A 和 5 分钟脚本”移入已解决。
- 更新 `docs/verification_matrix.md`，把 5 分钟演示 claim 改成包含 GPU SFT/DPO smoke。

## 验证

轻量检查命令：

```powershell
$paths = @('reports\interview\5分钟现场演示脚本.md','reports\interview\面试Q&A.md','reports\interview\claim_boundary_cheat_sheet.md','docs\verification_matrix.md','docs\interview_gap_backlog.md')
Select-String -LiteralPath $paths -Pattern 'llamafactory_gpu_smoke_2026-05-06|device: cuda:0|历史 GPU|llamafactory-train|clean-room CUDA'
```

检查结果：

- 5 分钟演示脚本已经引用 `reports/llamafactory_gpu_smoke_2026-05-06.md`。
- 5 分钟演示脚本明确展示 `device: cuda:0`。
- Q&A 和 claim boundary 已区分历史 GPU smoke 与 dedicated clean-room CUDA。
- backlog 已删除“是否把 GPU smoke 纳入 Q&A 和 5 分钟脚本”的下一轮建议。

## 距离面试要求还差什么

- 人工质量审查标签仍未填写，`fully_scored_rows = 0`。
- dedicated `llamafactory-train` 仍未完成 CUDA torch 对齐，不能 claim clean-room CUDA 复现完成。
- 跨机器 conda/CUDA 复现仍未验证。

## 面试要点

- 面试现场不需要重跑 SFT/DPO；直接展示 GPU smoke 报告即可。
- 最稳的说法是：历史 GPU 环境已跑通 SFT/DPO smoke，clean-room CUDA 是单独的复现缺口。
- 这能体现工程判断：先恢复可讲证据，再把环境复现作为边界继续推进。

## 自审结论

本轮是面试材料同步，不是新增训练能力。它关闭了“GPU smoke 已跑通但现场演示脚本未体现”的叙事缺口，同时保留了 clean-room CUDA 未完成的边界。
