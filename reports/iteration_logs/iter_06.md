# Iter 06：Routed-agent 边界案例与失败笔记

## 1. 本轮目标

补齐 backlog 中的 P1 缺口：routed-agent 边界 case 不够丰富、失败案例的 agent 视角不足。

## 2. 预期面试收益

- 面试官问“你的 agent 怎么处理跨域问题”时，有专门评测集和指标。
- 面试官问“有没有失败案例”时，不只讲抽象风险，而能指向具体样本。
- 项目叙事从 happy path 扩展到边界审查。

## 3. 成功标准

- 新增 6 到 10 条 routed-agent boundary cases
- 用现有 `eval-agent` 跑出真实指标
- 记录失败样本和下一步修法
- 同步更新 backlog、verification matrix 和面试材料

## 4. 这一步改了什么

- 新增 `data/eval/agent_dialogue_boundary_v1.jsonl`
- 新增 `data/eval/agent_dialogue_boundary_v1_schema.md`
- 新增 `docs/routed_agent_boundary_cases.md`
- 新增 `docs/routed_agent_failure_notes.md`
- 新增 `reports/iteration_logs/iter_06.md`
- 生成 `reports/agent_dialogue_boundary_v1_report.csv`
- 生成 `reports/agent_dialogue_boundary_v1_details.jsonl`
- 生成 `reports/agent_dialogue_boundary_v1_predictions.jsonl`

## 5. 实际验证结果

命令：

```powershell
.venv_cleanroom_runtime\Scripts\python.exe -m src.runtime.cli eval-agent --agent-backend langchain --embedding-backend tfidf --cases data/eval/agent_dialogue_boundary_v1.jsonl --output-path reports/agent_dialogue_boundary_v1_predictions.jsonl --metrics-out reports/agent_dialogue_boundary_v1_report.csv --details-out reports/agent_dialogue_boundary_v1_details.jsonl
```

第一版结果：

| Metric | Value |
| --- | --- |
| `case_count` | `8.0000` |
| `domain_accuracy` | `0.7500` |
| `grounded_answer_rate` | `1.0000` |
| `citation_support_rate` | `1.0000` |
| `clarification_accuracy` | `0.7500` |
| `final_task_success_rate` | `0.7500` |

失败集中在：

- `boundary_v1_002`
- `boundary_v1_008`

两者都属于 `SSI + student loan / TPD` 的跨域歧义。

## 6. 修复与回归

本轮继续修复了两个问题：

- `src/runtime/router.py`
  - 增加 `SSI + student loan / TPD` 的 cross-domain ambiguity rule
- `src/agents/base.py`
  - 将 `default_policy_retrieval` 等内部 tool note 映射为用户可见说明

回归结果：

| Metric | Value |
| --- | --- |
| `case_count` | `8.0000` |
| `domain_accuracy` | `1.0000` |
| `grounded_answer_rate` | `1.0000` |
| `citation_support_rate` | `1.0000` |
| `clarification_accuracy` | `1.0000` |
| `final_task_success_rate` | `1.0000` |

主 eval 回归：

- `eval-agent --agent-backend langchain --embedding-backend tfidf`：`PASS`
- `case_count = 10`
- 所有指标为 `1.0000`

## 7. 距离面试要求还差什么

本轮补齐了边界案例、失败笔记，并修复了第一批失败。

仍然没关闭的缺口：

1. 边界集还可以扩到 12 到 16 条
2. `langchain + local-model` full eval 仍未做
3. LangChain vs LangGraph 标准答法仍未系统化

## 8. 这一步对应的学习 / 面试要点是什么

- 学习要点：
  - routed-agent 的难点不是简单 domain 命中，而是跨域歧义和 fallback。
  - 失败样本应该保留为评测资产，而不是为了指标好看删掉。
  - 边界集可以驱动下一轮 router policy 修复。

- 面试要点：
  - 可以讲 boundary eval 第一版暴露了跨域歧义，修复后 8/8 通过。
  - 不能讲 fallback 已经生产级可靠。
  - 这轮最值得讲的是“失败样本如何驱动 router policy 修复”。

## 9. 下一轮建议

下一轮优先做：

1. LangChain vs LangGraph 标准答法
2. `langchain + local-model` curated eval
3. 扩充第二批 boundary cases
