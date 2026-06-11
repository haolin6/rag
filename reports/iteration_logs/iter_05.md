# Iter 05：Clean-room runtime install 验证

## 1. 本轮目标

关闭 backlog 中最后一个 P0 缺口：clean-room install 未验证。

本轮聚焦四域 routed-agent 的运行时复现，不把 CUDA PyTorch、本地模型和完整训练栈混入同一个验证目标。

## 2. 预期面试收益

- 面试官问“这个 agent demo 能不能在干净环境复现”时，可以给出明确证据。
- 可以清楚区分 runtime reproducibility 和 full ML/training reproducibility。
- 项目从“本机能跑”推进到“最小运行时能在干净 venv 里跑”。

## 3. 成功标准

- 新增 `requirements-runtime.txt`
- clean venv 成功安装 runtime manifest
- clean venv 通过 import check
- clean venv 跑通 `eval-router`
- clean venv 跑通 `eval-agent --agent-backend langchain`
- 文档、验证矩阵、backlog 同步更新

## 4. 这一步改了什么

- 新增 `requirements-runtime.txt`
- 新增 `reports/clean_room_runtime_install_2026-05-05.md`
- 新增 `reports/iteration_logs/iter_05.md`
- 更新 `src/agents/generators.py`
  - 将 `torch` 改成 local-model 路径懒加载，避免 template runtime 依赖 torch
- 更新 `docs/environment_reproducibility.md`
- 更新 `docs/verification_matrix.md`
- 更新 `docs/interview_gap_backlog.md`
- 更新 `docs/project_handbook.md`
- 更新 `README.md`
- 更新面试 Q&A 和 JD 对齐建议

## 5. 距离面试要求还差什么

本轮关闭的是 runtime clean-room install，不是完整 ML stack clean-room。

仍然没关闭的缺口：

1. routed-agent 边界 case 和失败 case 系统化
2. `langchain + local-model` full eval
3. LangChain vs LangGraph 标准答法系统化
4. full root `requirements.txt` clean-room install

## 6. 这一步对应的学习 / 面试要点是什么

- 学习要点：
  - 环境复现要按使用场景拆层：runtime、local-model、training stack。
  - 不应该为了证明 runtime 可复现而强迫安装 CUDA PyTorch。
  - Template backend 不需要 `torch`，因此 `torch` 应该是 local-model 路径的懒加载依赖。

- 面试要点：
  - 可以讲四域 routed-agent runtime 已通过 clean-room venv 验证。
  - 不能讲完整训练栈已经 clean-room 复现。
  - 如果对方问复现，先跑 `requirements-runtime.txt` 和 routed-agent smoke，再解释 full ML stack 的硬件边界。

## 7. 实际验证结果

本轮已完成：

- clean runtime import check：`PASS`
- clean runtime `eval-router`：`PASS`
- clean runtime `eval-agent --agent-backend langchain`：`PASS`

验证报告与产物：

- `reports/clean_room_runtime_install_2026-05-05.md`
- `reports/iter05_clean_router_report.csv`
- `reports/iter05_clean_agent_langchain_report.csv`

## 8. 自审结论

这轮有效关闭了 P0，但目标尚未完成，因为边界 case、local-model full eval 和面试材料细化仍在 backlog 中。

## 9. 下一轮建议

下一轮优先做：

1. routed-agent 边界 case 和失败 case
2. LangChain vs LangGraph 标准答法
3. `langchain + local-model` curated eval
