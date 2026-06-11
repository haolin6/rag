# Routed-Agent 边界案例说明

这份文档记录四域 routed-agent 第一组边界评测。它用于面试时回答：

- 系统怎么处理跨域问题
- 系统怎么处理无关问题
- 系统怎么处理带干扰关键词但其实仍属于单域的问题
- 目前还暴露哪些弱点

## 1. 数据集

- 数据文件：`data/eval/agent_dialogue_boundary_v1.jsonl`
- Schema：`data/eval/agent_dialogue_boundary_v1_schema.md`
- 样本数：14

第三批自然语言改写边界集：

- 数据文件：`data/eval/agent_dialogue_boundary_paraphrase_v1.jsonl`
- Schema：`data/eval/agent_dialogue_boundary_paraphrase_v1_schema.md`
- 样本数：16
- 报告：`reports/boundary_paraphrase_eval_v1_2026-05-05.md`

## 2. 覆盖类型

| Type | Case IDs | Expected Behavior |
| --- | --- | --- |
| 跨域福利边界 | `boundary_v1_001`, `boundary_v1_002`, `boundary_v1_008` | 进入 fallback / clarification，不硬答 |
| 无关业务 | `boundary_v1_003` | 进入 fallback，不误路由到四个公共服务域 |
| 单域但带干扰信息 | `boundary_v1_004`, `boundary_v1_007` | 仍然命中 `studentaid` 并给出引用 |
| 单域政策边界 | `boundary_v1_005`, `boundary_v1_006` | 命中 `irs` / `medicare` 并给出引用 |
| 第二批跨域关系问题 | `boundary_v1_009`, `boundary_v1_010`, `boundary_v1_012` | 进入 fallback / clarification，不硬答 |
| 同域内组合问题 | `boundary_v1_011`, `boundary_v1_013`, `boundary_v1_014` | 命中单一 domain 并给出引用 |

## 3. 推荐验证命令

```powershell
.venv_cleanroom_runtime\Scripts\python.exe -m src.runtime.cli eval-agent --agent-backend langchain --embedding-backend tfidf --cases data/eval/agent_dialogue_boundary_v1.jsonl --output-path reports/agent_dialogue_boundary_v1_predictions.jsonl --metrics-out reports/agent_dialogue_boundary_v1_report.csv --details-out reports/agent_dialogue_boundary_v1_details.jsonl
```

## 4. 当前结果

已用 clean runtime venv 跑过：

- 报告：`reports/agent_dialogue_boundary_v1_report.csv`
- 细节：`reports/agent_dialogue_boundary_v1_details.jsonl`
- 预测：`reports/agent_dialogue_boundary_v1_predictions.jsonl`

最新指标：

| Metric | Value |
| --- | --- |
| `case_count` | `14.0000` |
| `domain_accuracy` | `1.0000` |
| `grounded_answer_rate` | `1.0000` |
| `citation_support_rate` | `1.0000` |
| `clarification_accuracy` | `1.0000` |
| `final_task_success_rate` | `1.0000` |

第三批 paraphrase boundary eval 最新指标：

| Metric | Value |
| --- | --- |
| `case_count` | `16.0000` |
| `domain_accuracy` | `1.0000` |
| `grounded_answer_rate` | `1.0000` |
| `citation_support_rate` | `1.0000` |
| `clarification_accuracy` | `1.0000` |
| `final_task_success_rate` | `1.0000` |

## 5. 修复记录

第一版 8-case 边界评测曾暴露两个失败样本：

| Case | Expected | Initial Actual | 说明 |
| --- | --- | --- | --- |
| `boundary_v1_002` | `fallback` | `studentaid` | 用户同时提到 `SSI` 和学生贷款 `TPD`，系统直接进入 StudentAid，而不是先澄清用户要问 SSI 还是贷款减免 |
| `boundary_v1_008` | `fallback` | `studentaid` | 用户问 SSI 是否会自动免掉 federal student loan，系统给出 StudentAid 证据，但没有先处理 SSI 与 TPD 的边界 |

已修复：

- 在 `src/runtime/router.py` 增加 `SSI + student loan / TPD` 的 cross-domain ambiguity rule。
- 在 `src/agents/base.py` 将内部 tool note 映射成用户可见说明，避免 `default_policy_retrieval` 泄漏到回答里。
- 回归 `agent_dialogue_boundary_v1` 后 8 条全部通过。

第二批扩充到 14 条后，又暴露 3 个关系型跨域失败：

| Case | Expected | Initial Actual | 说明 |
| --- | --- | --- | --- |
| `boundary_v1_009` | `fallback` | `medicare` | 用户问社保退休金是否影响 Medicare Part B penalty，属于 SSA/Medicare 关系问题 |
| `boundary_v1_010` | `fallback` | `irs` | 用户问 IRS payment plan 是否影响 Medicare premium，属于 IRS/Medicare 关系问题 |
| `boundary_v1_012` | `fallback` | `studentaid` | 用户问 IRS ITIN 是否能替代 FAFSA eligible noncitizen 要求，属于 StudentAid/IRS 关系问题 |

已修复：

- 在 `src/runtime/router.py` 增加通用 cross-domain relationship detector。
- 回归后 14 条全部通过。

第三批 16 条自然语言改写样本初跑暴露 6 个失败：

| Case | Expected | Initial Actual | 说明 |
| --- | --- | --- | --- |
| `boundary_para_v1_001` | `fallback` | `medicare` | “先办哪个”没有被识别成 SSA/Medicare 跨域关系 |
| `boundary_para_v1_003` | `fallback` | `studentaid` | “ITIN 顶替 FAFSA eligible noncitizen”没有被识别成 IRS/StudentAid 边界 |
| `boundary_para_v1_004` | `fallback` | `irs` | “IRS payment plan 会让 Medicare premium 变贵吗”没有触发 IRS/Medicare 关系 fallback |
| `boundary_para_v1_005` | `fallback` | `medicare` | “是不是 Medicare Part B 就不会罚”没有触发 SSA/Medicare 关系 fallback |
| `boundary_para_v1_011` | `fallback` | `irs` | 消费退款问题因为带 `IRS` 被误路由 |
| `boundary_para_v1_014` | `fallback` | `medicare` | 当前知识库不覆盖 Medigap 海外急诊，但 router 仍硬路由 Medicare |

已修复：

- 扩展 colloquial relationship markers，例如 `先办`、`哪个先`、`顶替`、`会让`、`是不是`。
- 增加 consumer refund fallback detector，避免把支付宝/商家/商品退款误路由到 IRS。
- 增加 `Medigap + overseas/travel/emergency` unsupported-topic fallback。
- 增加 StudentAid TPD qualification exception，避免把合法的 TPD 资格路径问题误判成跨域。
- 回归第三批 16 条、原 14 条、router eval、local-model quality eval 后全部通过。

## 6. 面试讲法

可以讲：

> 我没有只做单域命中样本，还单独做了三批 boundary eval。第一批暴露 `SSI + TPD/student loan` 的硬路由问题，第二批暴露“问 A 是否影响 B”的关系型跨域问题，第三批用更自然的口语、中英混合和误导关键词又暴露了 6 个失败。我随后加了 ambiguity rule、relationship detector、consumer-refund fallback 和 unsupported Medigap topic detector，并回归到原 14 条和第三批 16 条全部通过。

不能讲：

- 这些样本足以证明完整多 domain 泛化。
- fallback 策略已经生产可用。
- 所有跨域问题都能正确拆解。
