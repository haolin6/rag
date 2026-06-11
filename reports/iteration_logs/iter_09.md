# Iter 09：第二批 routed-agent 边界 case 与通用跨域歧义策略

## 1. 本轮目标

继续关闭 backlog 中的 P1 缺口：routed-agent 第二批边界 case 未扩充。

本轮把 boundary eval 从 8 条扩到 14 条，补充 IRS/Medicare、SSA/Medicare、StudentAid/IRS 等跨域关系型问题。

## 2. 预期面试收益

- 面试官问“跨域问题怎么处理”时，有更多覆盖面。
- 能讲清楚 first pass 失败、定位原因、修复策略和回归结果。
- 证明 router 不是只靠低置信度 fallback，也能显式识别关系型跨域问题。

## 3. 成功标准

- boundary eval 扩到 12 到 16 条
- 记录新增失败样本
- 修复可解释的跨域歧义
- 主 eval 不被误伤

## 4. 这一步改了什么

- 更新 `data/eval/agent_dialogue_boundary_v1.jsonl`
  - 从 8 条扩到 14 条
- 更新 `src/runtime/router.py`
  - 增加通用 cross-domain relationship detector
  - 覆盖 `ssa/medicare`、`irs/medicare`、`studentaid/irs`、`ssa/studentaid`
- 更新 `docs/routed_agent_boundary_cases.md`
- 更新 `docs/routed_agent_failure_notes.md`
- 更新 `docs/verification_matrix.md`
- 更新 `docs/interview_gap_backlog.md`
- 更新 `reports/interview/面试Q&A.md`

## 5. 实际验证结果

### 5.1 第一版 14-case 结果

扩充到 14 条后，first pass 结果为：

| Metric | Value |
| --- | --- |
| `case_count` | `14.0000` |
| `domain_accuracy` | `0.7857` |
| `grounded_answer_rate` | `1.0000` |
| `citation_support_rate` | `1.0000` |
| `clarification_accuracy` | `0.7857` |
| `final_task_success_rate` | `0.7857` |

失败集中在：

- `boundary_v1_009`：SSA retirement 与 Medicare Part B penalty 的关系问题
- `boundary_v1_010`：IRS payment plan 与 Medicare premium 的关系问题
- `boundary_v1_012`：StudentAid SSN / FAFSA eligibility 与 IRS ITIN 的关系问题

### 5.2 修复后结果

命令：

```powershell
.venv_cleanroom_runtime\Scripts\python.exe -m src.runtime.cli eval-agent --agent-backend langchain --embedding-backend tfidf --cases data/eval/agent_dialogue_boundary_v1.jsonl --output-path reports/agent_dialogue_boundary_v1_predictions.jsonl --metrics-out reports/agent_dialogue_boundary_v1_report.csv --details-out reports/agent_dialogue_boundary_v1_details.jsonl
```

修复后结果：

| Metric | Value |
| --- | --- |
| `case_count` | `14.0000` |
| `domain_accuracy` | `1.0000` |
| `grounded_answer_rate` | `1.0000` |
| `citation_support_rate` | `1.0000` |
| `clarification_accuracy` | `1.0000` |
| `final_task_success_rate` | `1.0000` |

主 eval 回归：

- `eval-agent --agent-backend langchain --embedding-backend tfidf`：`PASS`
- `case_count = 10`
- 所有指标为 `1.0000`

## 6. 距离面试要求还差什么

仍然没关闭：

1. 面试材料迁移答法压缩
2. full ML stack clean-room install
3. 更大规模 local-model 质量评测

## 7. 这一步对应的学习 / 面试要点是什么

- 学习要点：
  - 跨域问题不一定表现为低置信度；有些是高置信度硬路由但语义上应该澄清。
  - 对这种问题，router 需要显式 ambiguity policy，而不是只依赖 softmax confidence。
  - boundary eval 应该随着系统能力迭代扩充，而不是一次性写完。

- 面试要点：
  - 可以讲 boundary eval 已从 8 条扩到 14 条，并回归通过。
  - 可以讲最关键修复是 cross-domain relationship detector。
  - 不能讲这已经覆盖所有跨域政策组合。

## 8. 下一轮建议

下一轮优先做：

1. 面试材料迁移答法压缩
2. full ML stack clean-room install 是否值得做的成本评估
