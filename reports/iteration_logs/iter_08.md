# Iter 08：LangChain + local-model full eval

## 1. 本轮目标

关闭 backlog 中的 P1 缺口：`langchain + local-model` full eval 未验证。

## 2. 预期面试收益

- 面试官问“LangChain 只是 template 对照，还是接了本地模型”时，可以回答：本地模型不仅单条 smoke 通过，10 条 teaching eval 也跑通。
- 这让 LangChain 接入从“路径可用”提升到“评测路径可复现”。
- 同时保留边界：这不是大规模质量评测，也不是生产 serving。

## 3. 成功标准

- `eval-agent --agent-backend langchain --response-mode local-model` 能跑完整 `agent_dialogue_eval_v1`
- 输出 predictions / report / details 三类产物
- 指标写入验证矩阵
- backlog 移除对应缺口

## 4. 这一步改了什么

- 新增 `reports/langchain_local_model_full_eval_2026-05-05.md`
- 新增 `reports/iteration_logs/iter_08.md`
- 生成 `reports/agent_dialogue_eval_v1_langchain_local_model_predictions.jsonl`
- 生成 `reports/agent_dialogue_eval_v1_langchain_local_model_report.csv`
- 生成 `reports/agent_dialogue_eval_v1_langchain_local_model_details.jsonl`
- 更新 `docs/verification_matrix.md`
- 更新 `docs/interview_gap_backlog.md`
- 更新 `docs/project_handbook.md`
- 更新 `reports/interview/面试Q&A.md`

## 5. 实际验证结果

命令：

```powershell
C:\Users\haolin6\anaconda3\envs\minimind\python.exe -m src.runtime.cli eval-agent --agent-backend langchain --response-mode local-model --embedding-backend tfidf --output-path reports/agent_dialogue_eval_v1_langchain_local_model_predictions.jsonl --metrics-out reports/agent_dialogue_eval_v1_langchain_local_model_report.csv --details-out reports/agent_dialogue_eval_v1_langchain_local_model_details.jsonl
```

结果：

| Metric | Value |
| --- | --- |
| `case_count` | `10.0000` |
| `domain_accuracy` | `1.0000` |
| `grounded_answer_rate` | `1.0000` |
| `citation_support_rate` | `1.0000` |
| `clarification_accuracy` | `1.0000` |
| `final_task_success_rate` | `1.0000` |

额外检查：

- 未发现 `default_policy_retrieval`
- 未发现 `generic_policy_question`
- 未发现 `Traceback`
- 未发现空 answer payload

## 6. 距离面试要求还差什么

仍然没关闭：

1. routed-agent 第二批边界 case
2. 训练到 agent 迁移答法压缩
3. full ML stack clean-room install

## 7. 这一步对应的学习 / 面试要点是什么

- 学习要点：
  - 不能只说“接口接好了”，必须跑完整 eval path。
  - local-model full eval 要和 template eval 分开记录。
  - 指标通过不等于大规模质量验证，仍要保留边界。

- 面试要点：
  - 可以讲 `native / langchain / langchain+local-model` 三条路径都有证据。
  - 不能讲 local-model 已经生产级稳定。
  - 这条证据能证明你不是只会 prompt/template，也能把 LangChain 接到本地模型生成。

## 8. 下一轮建议

下一轮优先做：

1. 第二批 routed-agent boundary cases
2. 面试材料迁移答法压缩
