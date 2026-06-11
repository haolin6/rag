# Routed-Agent 失败案例笔记

这份笔记记录四域 routed-agent 当前最有价值的失败模式。它不是为了证明系统完美，而是为了面试时能讲清楚：我如何发现问题、如何界定风险、下一步怎么修。

## 1. 当前失败模式总览

| Failure Mode | Evidence | Impact | Next Fix |
| --- | --- | --- | --- |
| 跨域残障/福利问题被硬路由到 StudentAid | `boundary_v1_002`, `boundary_v1_008` | 用户其实可能在问 SSI、SSA disability、TPD discharge 或它们的关系，直接回答会模糊政策边界 | 已在 `src/runtime/router.py` 增加 cross-domain ambiguity detector，并回归通过 |
| 关系型跨域问题被高置信度硬路由 | `boundary_v1_009`, `boundary_v1_010`, `boundary_v1_012` | 用户问 A 是否影响 B，本质需要先澄清两个制度之间的关系，不能只按关键词命中一个域 | 已在 `src/runtime/router.py` 增加 cross-domain relationship detector，并回归通过 |
| 口语化跨域关系词未覆盖 | `boundary_para_v1_001`, `boundary_para_v1_003`, `boundary_para_v1_004`, `boundary_para_v1_005` | 用户不会总说“影响/替代”，也会说“先办哪个/顶替/会让/是不是” | 已扩展 colloquial relationship markers，并回归通过 |
| 误导性公共服务关键词导致无关问题硬路由 | `boundary_para_v1_011` | 用户问支付宝/商家退款，但带了 IRS 关键词，旧 router 误认为税务问题 | 已增加 consumer refund fallback detector |
| 当前知识库未覆盖的 Medicare-adjacent 子主题被硬答 | `boundary_para_v1_014` | Medigap 海外急诊属于 Medicare-adjacent，但不在教学知识库覆盖范围 | 已增加 unsupported `Medigap + travel/emergency` fallback |
| template answer 会拼出 `default_policy_retrieval` 这类工具说明 | `agent_dialogue_boundary_v1_predictions.jsonl` | 影响回答自然度，面试时会被问到生成层是否足够 polish | 已在 `src/agents/base.py` 将内部 note 映射成用户可见说明 |
| local-model 结构指标绿但答案可能泛化 | 旧版 `agent_dialogue_local_model_quality_v1` 预测 | 只看路由和 citation 不足以证明生成质量 | 已增加 32-case quality eval 和二次 audit，修复 role mapping 与 citation marker |

## 2. 为什么不直接把失败样本删掉

这些失败样本比全绿指标更有面试价值，因为它们能说明系统边界：

- 当前四域 demo 是教学级 routed-agent，不是生产级政策助手。
- 低风险问题可以给引用回答，高歧义跨域问题应该先澄清。
- 当前 router 主要靠 domain profile、keyword boost 和 confidence gate，还没有复杂的 cross-domain ambiguity policy。

## 3. 推荐修复顺序

1. 继续做人工偏好或更大规模自然问法审查，避免自动规则过拟合。
2. 补英文版简历项目描述。
3. 把常用验证命令封装成 `scripts/` 级别的一键入口。

## 4. 面试中的稳妥说法

可以这样讲：

> 我专门做了多批 boundary eval。第一版失败集中在 SSI 与学生贷款 TPD 的跨域歧义；第二批暴露“问 A 是否影响 B”的关系型跨域问题；第三批用更口语化和中英混合问法，又暴露了“先办哪个/顶替/会让/支付宝退款/Medigap 海外急诊”这些问题。我随后做最小 router 修复，并回归到原 14 条和第三批 16 条全部通过。
