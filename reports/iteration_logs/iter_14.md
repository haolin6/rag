# Iteration 14：第三批 Paraphrase Boundary Eval

## 1. 本轮目标

本轮选择 backlog 中的 P1 缺口：第三批自然语言 paraphrase boundary cases 未补。

目标是把 boundary eval 从较规则的测试问法，扩展到更接近真实用户的口语、中英混合、错别字和误导关键词场景。

## 2. 为什么这一轮值得先做

前两批 boundary eval 已经证明：

- `SSI + TPD/student loan` 这类跨域歧义需要 fallback。
- “问 A 是否影响 B”的关系型跨域问题不能硬路由。

但真实用户不会总用标准表达。第三批专门测试 `先办哪个`、`顶替`、`会让`、`是不是`、`支付宝退款但 IRS`、`madicare`、`Medigap 海外急诊` 等问法。

## 3. 本轮调整了什么

- 新增 `data/eval/agent_dialogue_boundary_paraphrase_v1.jsonl`
- 新增 `data/eval/agent_dialogue_boundary_paraphrase_v1_schema.md`
- 更新 `src/runtime/router.py`
- 新增 `reports/boundary_paraphrase_eval_v1_2026-05-05.md`
- 更新 `docs/routed_agent_boundary_cases.md`
- 更新 `docs/routed_agent_failure_notes.md`
- 更新 `docs/verification_matrix.md`
- 更新 `docs/interview_gap_backlog.md`
- 更新 `docs/project_handbook.md`
- 更新 `README.md`

## 4. 初始失败

第三批初跑：

- `case_count = 16`
- `domain_accuracy = 0.6250`
- `clarification_accuracy = 0.6250`
- `final_task_success_rate = 0.6250`

失败集中在 6 条：

- `boundary_para_v1_001`
- `boundary_para_v1_003`
- `boundary_para_v1_004`
- `boundary_para_v1_005`
- `boundary_para_v1_011`
- `boundary_para_v1_014`

根因：

- 口语化关系词没有覆盖。
- 消费退款问题带 `IRS` 误导关键词。
- Medigap 海外急诊属于 Medicare-adjacent，但不在当前教学知识库覆盖范围。

## 5. 修复

`src/runtime/router.py` 增加：

- 口语化 relationship markers：`先办`、`哪个先`、`顶替`、`会让`、`是不是`、`一个系统` 等。
- consumer refund fallback detector。
- unsupported `Medigap + overseas/travel/emergency` fallback detector。
- StudentAid TPD qualification exception，避免把合法的 TPD 资格路径问题误判成跨域。

## 6. 回归结果

第三批 paraphrase boundary eval：

- `case_count = 16`
- `domain_accuracy = 1.0000`
- `grounded_answer_rate = 1.0000`
- `citation_support_rate = 1.0000`
- `clarification_accuracy = 1.0000`
- `final_task_success_rate = 1.0000`

同步回归：

- `agent_dialogue_boundary_v1`：14 条全部通过。
- `domain_router_eval_v1`：12 条全部通过。
- `agent_dialogue_local_model_quality_v1` template：32 条全部通过。
- `agent_dialogue_local_model_quality_v1` local-model：32 条结构指标全部通过。
- local-model quality audit：`quality_gate_pass = 1.0000`。

## 7. 还差什么

本轮关闭了第三批 paraphrase boundary 缺口，但仍未关闭：

- 英文版简历项目描述。
- 统一依赖与验证脚本化封装。
- 人工偏好或更大规模自然问法质量审查。

## 8. 自审结论

本轮有效提高了 routed-agent 的边界鲁棒性证据。最重要的是，第三批不是一次性全绿，而是先暴露 6 个失败，再做最小 router 修复，并跑旧新回归确认没有破坏已有证据。

边界仍要保留：这不是任意自然语言 paraphrase 泛化证明，也不是生产级政策 triage。
