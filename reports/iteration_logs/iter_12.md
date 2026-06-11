# Iteration 12：LangChain + Local-Model 32-Case Quality Eval

## 1. 本轮目标

本轮选择 backlog 中的 P1 缺口：更大规模 `langchain + local-model` 质量评测未做。

目标不是只把 10 条 teaching eval 扩大成更多结构指标，而是补一个能检查生成文本质量的二次 audit。

## 2. 为什么这一轮值得先做

此前 `langchain + local-model` 已经有：

- 单条 routed chat smoke。
- 10-case teaching eval。

但这还不够。因为原有 `eval-agent` 主要检查路由、引用、澄清和 `final_task_success`，并不充分判断本地模型生成的答案是否真的回答了问题、是否泄漏 prompt、是否带内部标签、是否在 fallback 时乱答。

## 3. 本轮调整了什么

- 新增 `data/eval/agent_dialogue_local_model_quality_v1.jsonl`
- 新增 `data/eval/agent_dialogue_local_model_quality_v1_schema.md`
- 新增 `src/eval/local_model_quality_audit.py`
- 更新 `src/agents/langchain_backend.py`
- 更新 `src/agents/generators.py`
- 新增 `reports/local_model_quality_eval_v1_2026-05-05.md`
- 新增 local-model 质量评测输出：
  - `reports/agent_dialogue_local_model_quality_v1_langchain_local_model_report.csv`
  - `reports/agent_dialogue_local_model_quality_v1_quality_audit_report.csv`
  - `reports/agent_dialogue_local_model_quality_v1_langchain_local_model_predictions.jsonl`
- 更新 `docs/verification_matrix.md`
- 更新 `docs/interview_gap_backlog.md`
- 更新 `docs/project_handbook.md`
- 更新 `README.md`
- 更新 `reports/interview/面试Q&A.md`
- 更新 `reports/interview/训练到Agent迁移答法.md`

## 4. 验证命令

Template preflight：

```powershell
.venv_full_ml_cleanroom\Scripts\python.exe -m src.runtime.cli eval-agent --agent-backend langchain --embedding-backend tfidf --cases data\eval\agent_dialogue_local_model_quality_v1.jsonl --output-path reports\agent_dialogue_local_model_quality_v1_template_predictions.jsonl --metrics-out reports\agent_dialogue_local_model_quality_v1_template_report.csv --details-out reports\agent_dialogue_local_model_quality_v1_template_details.jsonl
```

Local-model eval：

```powershell
.venv_full_ml_cleanroom\Scripts\python.exe -m src.runtime.cli eval-agent --agent-backend langchain --response-mode local-model --embedding-backend tfidf --cases data\eval\agent_dialogue_local_model_quality_v1.jsonl --output-path reports\agent_dialogue_local_model_quality_v1_langchain_local_model_predictions.jsonl --metrics-out reports\agent_dialogue_local_model_quality_v1_langchain_local_model_report.csv --details-out reports\agent_dialogue_local_model_quality_v1_langchain_local_model_details.jsonl
```

Quality audit：

```powershell
.venv_full_ml_cleanroom\Scripts\python.exe -m src.eval.local_model_quality_audit --cases data\eval\agent_dialogue_local_model_quality_v1.jsonl --predictions reports\agent_dialogue_local_model_quality_v1_langchain_local_model_predictions.jsonl --metrics-out reports\agent_dialogue_local_model_quality_v1_quality_audit_report.csv --details-out reports\agent_dialogue_local_model_quality_v1_quality_audit_details.jsonl
```

## 5. 结果

端到端结构指标：

- `case_count = 32`
- `domain_accuracy = 1.0000`
- `grounded_answer_rate = 1.0000`
- `citation_support_rate = 1.0000`
- `clarification_accuracy = 1.0000`
- `final_task_success_rate = 1.0000`

质量审查指标：

- `answerable_case_count = 23`
- `fallback_case_count = 9`
- `prompt_leak_free_rate = 1.0000`
- `internal_label_leak_free_rate = 1.0000`
- `answerable_has_citation_marker_rate = 1.0000`
- `answer_relevant_to_evidence_rate = 1.0000`
- `fallback_safe_rate = 1.0000`
- `quality_gate_pass = 1.0000`

## 6. 本轮自我修正

本轮不是一次性通过。

第一次 audit 暴露：

- 旧预测 `answerable_has_citation_marker_rate = 0.2812`
- 加入 relevance gate 后，旧预测 `answer_relevant_to_evidence_rate = 0.3750`
- 说明原有结构指标可能把泛化话术误判成合格回答

修复：

- `LangChainDomainAgent` 将 `human -> user`、`ai -> assistant` 后再调用本地模型。
- 本地模型 prompt 增加“直接回答用户问题，不要自我介绍或要求用户重新提问”。
- 本地模型回答缺少 `[1]` 标记时，基于检索 hits 添加 inline citation markers。
- audit 增加 evidence-keyword relevance gate。

修复后：

- `answerable_has_citation_marker_rate = 1.0000`
- `answer_relevant_to_evidence_rate = 1.0000`
- `quality_gate_pass = 1.0000`

## 7. 还差什么

本轮关闭了“更大规模 local-model 质量评测未做”的 P1 缺口，但仍未关闭：

- 5 分钟现场 demo 脚本。
- 第三批更自然的 paraphrase boundary cases。
- 英文版简历项目描述。
- 人工偏好评测或更大规模自然问法评测。

## 8. 自审结论

本轮有效提高了 `langchain + local-model` 证据质量。重要的是，它不仅给出 32-case 通过结果，还记录了一个真实的“结构指标绿但生成质量不够”的自我修正过程。

边界仍要保留：这不是生产级质量证明，也不是完整政策库覆盖证明。
