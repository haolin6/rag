# Iter 02：依赖 manifest 与环境复现说明

## 1. 本轮目标

关闭第一阶段 backlog 里的 P0 缺口：缺正式依赖 manifest。

本轮目标不是重新训练模型，而是让项目从“当前机器能跑”推进到“依赖范围可以被审计、复现命令可以被执行、剩余环境边界说得清楚”。

## 2. 预期面试收益

- 面试官问“这个项目怎么复现”时，可以直接指向 `requirements.txt` 和环境复现文档。
- 面试官追问 LangChain、RAG、LoRA/DPO 依赖时，可以解释哪些是 v1 runtime 必需，哪些是本地模型/训练评测扩展依赖。
- 不再把 LlamaFactory、tau2-bench、routed-agent v1 的依赖混成一团。

## 3. 成功标准

- 根目录存在正式 `requirements.txt`
- 有一份环境复现文档说明当前已验证环境、安装命令、smoke 命令和未验证边界
- `verification_matrix` 将 manifest 状态从 `unverified` 更新为 `verified / partial`
- `interview_gap_backlog` 移除“缺正式依赖 manifest”作为 P0
- 本轮至少完成一次依赖导入检查和 routed-agent smoke

## 4. 这一步改了什么

- 新增 `requirements.txt`
- 新增 `docs/environment_reproducibility.md`
- 新增 `reports/iteration_logs/iter_02.md`
- 更新 `README.md`
- 更新 `docs/project_handbook.md`
- 更新 `docs/verification_matrix.md`
- 更新 `docs/interview_gap_backlog.md`

## 5. 距离面试要求还差什么

本轮关闭的是“manifest 是否存在”这个缺口，但没有完全关闭“新机器一键复现”。

仍然没关闭的缺口：

1. 还没有在全新空环境里执行 `pip install -r requirements.txt`
2. `langchain + local-model` 还没有正式验证报告
3. 还缺统一总架构图
4. routed-agent 边界 case 仍然不够系统

## 6. 这一步对应的学习 / 面试要点是什么

- 学习要点：
  - 依赖复现要区分“当前环境快照”和“全新环境已验证”
  - PyTorch/CUDA 依赖不能简单写成普通 Python 包，需要说明硬件和 wheel 边界
  - 顶层项目 manifest 不应该冒充 vendored 训练框架的完整依赖说明

- 面试要点：
  - 可以讲“依赖范围已 manifest 化”
  - 不能讲“任何机器都已经一键复现验证过”
  - 如果对方问复现，先跑 routed-agent smoke，再讨论本地模型权重和训练环境

## 7. 自审结论

本轮有效推进了项目可信度，但仍需保持边界：

- `requirements.txt` 是当前本机环境的可审计快照
- `docs/environment_reproducibility.md` 是复现流程说明
- clean-room install 仍是 `partial`，不能讲成已完全验证

## 8. 实际验证结果

本轮已完成：

- 依赖导入检查：`PASS`
- `eval-router --embedding-backend tfidf`：`PASS`
- `eval-agent --agent-backend langchain --embedding-backend tfidf`：`PASS`

验证报告：

- `reports/environment_manifest_check_2026-05-05.md`
- `reports/iter02_router_report.csv`
- `reports/iter02_agent_langchain_report.csv`

## 9. 下一轮建议

下一轮优先做：

1. `langchain + local-model` 正式验证
2. 统一总架构图

如果当前机器跑 local-model 太慢或不稳定，则先补总架构图。
