# Iter 04：LangChain + local-model 路径验证

## 1. 本轮目标

关闭 backlog 中的 P0 缺口：`langchain + local-model` 未正式验证。

本轮目标是先证明路径真实可跑：自建 router 仍然控制分域，LangChain backend 调用本地模型生成，CLI 能输出最终结果。

## 2. 预期面试收益

- 可以把 LangChain 对照从“template 路径已验证”推进到“本地模型路径也有 smoke 证据”。
- 面试官问“你只是接了模板，还是能接本地模型”时，可以指向本轮报告。
- 同时保留边界：这不是完整质量评测，也不是生产级 local-model serving。

## 3. 成功标准

- `--agent-backend langchain --response-mode local-model` 能运行单条 routed chat
- 本地模型 checkpoint 能加载
- 最终响应能打印到 Windows PowerShell
- 发现的问题要修入代码，并写入验证报告

## 4. 这一步改了什么

- 修复 `src/agents/generators.py`
  - `LocalModelAnswerGenerator.generate_from_messages(...)` 现在会先调用 `_ensure_loaded()`
- 修复 `src/runtime/cli.py`
  - CLI 启动时将 `stdout/stderr` reconfigure 为 UTF-8
- 新增 `reports/langchain_local_model_smoke_2026-05-05.md`
- 新增 `reports/iteration_logs/iter_04.md`
- 更新 `docs/verification_matrix.md`
- 更新 `docs/interview_gap_backlog.md`
- 更新 `docs/project_handbook.md`
- 更新 `reports/interview/面试Q&A.md`

## 5. 距离面试要求还差什么

本轮关闭的是“路径是否能跑”的问题，但仍没关闭：

1. `response-mode local-model` 的 full eval 质量评测
2. clean-room install 验证
3. routed-agent 边界 case 和失败 case 系统化

## 6. 这一步对应的学习 / 面试要点是什么

- 学习要点：
  - 框架 backend 很容易绕过 native path 的初始化逻辑，local-model 这种资源型依赖尤其要做真实 smoke。
  - Windows CLI 输出不是小问题；模型可能生成 Unicode 内容，输出编码必须能承载。
  - “路径 smoke 通过”和“质量评测通过”要分开讲。

- 面试要点：
  - 可以讲 LangChain backend 已经接到本地模型生成路径。
  - 不能讲 local-model 已经完成完整评测或质量调优。
  - 这次修复能体现工程审查能力：不是只写架构图，也能发现并修掉实际运行路径的问题。

## 7. 自审结论

这轮是有效补强，但要保持边界：`langchain + local-model` 已有单条 smoke 证据，不等于 full eval 通过。

## 8. 实际验证结果

本轮已完成：

- `python -m compileall src`：`PASS`
- `chat --agent-backend langchain --response-mode local-model`：`PASS`
- `eval-agent --agent-backend langchain --embedding-backend tfidf` template regression：`PASS`

验证报告与产物：

- `reports/langchain_local_model_smoke_2026-05-05.md`
- `reports/iter04_agent_langchain_template_report.csv`
- `reports/iter04_agent_langchain_template_predictions.jsonl`
- `reports/iter04_agent_langchain_template_details.jsonl`

## 9. 下一轮建议

下一轮优先做：

1. clean-room install 验证
2. routed-agent 边界 case
3. local-model full eval 质量评估
