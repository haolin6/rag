# RAG 召回与精排下一步调整方向

日期：2026-05-27

用途：记录后续围绕 chunking、retrieval、rerank、eval 和默认切换标准的讨论结论。后续每次讨论如果形成新结论，应优先维护这张表。

| 编号 | 方向 | 当前现状 | 下一步要做什么 | 评价方式 | 可以切换/验收的标准 | 优先级 | 状态 |
|---|---|---|---|---|---|---|---|
| 1 | 构建 v2-native span 检索评测集 | 当前已有 `retrieval_semantic_v2_eval.jsonl`，但只有 10 条 anchor case；新增 natural eval 主要是 v1-source 标题/关键词评测。 | 从 Doc2Dial `validation` 的 `ssa` 和 `studentaid` 中抽取 `query_solution` 用户问题，用 `references.sp_id` 作为 gold span，生成 `semantic_v2_native_natural_eval`。 | `span_hit@1`、`span_hit@k`、`span_mrr`，并按 domain 分桶统计。 | 至少先生成 500 条左右干净 validation case；每条 case 必须有 query、domain、doc_id、gold `sp_id`、可选 dialogue history。 | P0 | 待做 |
| 2 | 明确可用问题范围 | 原始 Doc2Dial 全部四域共有 26,434 个 user turns；当前项目能直接用 v2 span 评测的是 `ssa` 和 `studentaid`。 | 不把全部问题直接当 eval；优先使用 validation 中 `ssa + studentaid` 的 `query_solution`，过滤 `yes/no/a` 等短回复。 | 统计候选数、过滤后数量、gold span 覆盖率。 | validation 中可先得到约 565 条 `query_solution`，严格过滤非短句和问号后约 520 条。 | P0 | 已分析，待落地 |
| 3 | Chunking v2.5 方向 | `semantic_v2_clean` 已按 Doc2Dial section/span group 生成 chunk，并保留 `span_ids`；但仍存在长 chunk、短片段、导航文本、重复 section 等问题。 | 保持“政策文档 span/section 作为证据单元”的方向，继续清洗噪声；必要时做 parent-child retrieval：小 chunk 检索，父 section 供生成。 | chunk 统计、噪声审计、span eval、answer-level eval。 | v2.5 在 span eval 和 answer eval 上都不低于 v1/当前 v2，并且引用更可追溯。 | P1 | 待做 |
| 4 | 粗召回 retrieval 对比 | 已新增 `bm25_only`、`dense_only`、`hybrid_rrf`；当前小样本 natural eval 上 `dense_only` 和 `hybrid_rrf` 都达到 1.0，但样本饱和。 | 在 v2-native span eval 上重新比较 `bm25_only`、`dense_only`、`hybrid_rrf`，并记录 `retrieval_backend` 和 `score_components`。 | `span_hit@1`、`span_hit@k`、`span_mrr`、domain breakdown、latency。 | 新默认必须在 top-rank 指标上稳定优于旧默认，且 `span_hit@k` 不下降。 | P0 | 已实现候选，待新 eval 验证 |
| 5 | Rerank 对比 | 已新增 `none`、`lexical`、`cross_encoder_raw`、`cross_encoder_top10`、`cross_encoder_fused`；当前 10 条 semantic anchor eval 上 raw cross-encoder 没有赢，`fused` 的 MRR 略高。 | 在 v2-native span eval 上重新跑 rerank ablation，重点比较 `none` 与 `cross_encoder_fused`。 | `span_hit@1`、`span_mrr`、answer-level、latency。 | 只有当 rerank 提升 top-rank 和最终答案，同时延迟可接受，才切默认；否则保留为可选 ablation。 | P1 | 已实现候选，待新 eval 验证 |
| 6 | Answer-level 评测 | 当前 answer-level eval 是小规模 checklist/关键词/引用检查；不是完全客观指标。 | 为 v2-native case 增加 answer checklist：`must_include`、`must_not_include`、expected citation span/source。必要时加入 LLM judge 或 entailment model 辅助。 | `answer_pass_rate`、`citation_support_rate`、`unsupported_claim_rate`。 | 报告中必须标明这是 checklist/judge-assisted，不把它说成完全客观；抽样人工复核。 | P1 | 待设计 |
| 7 | Citation support 判断 | 已新增 claim-level `rules` verifier 和 per-claim details；默认 runtime 仍关闭。 | 下一步补多 claim / 多 citation / full hit context failure slice；再考虑 NLI 或 LLM judge。 | supported / partially_supported / unsupported / contradicted / not_verifiable。 | 引用必须支撑关键结论；不允许只“有引用”但引用内容不支持答案；默认启用前必须有 owner review。 | P2 | F/G 第一版已验收，默认关闭 |
| 8 | Unsupported claim 控制 | 已在 `claim_grounding_v1` 上实现 audit/repair/strict 指标；repair/strict 仅显式开启。 | 扩展 curated cases，重点看多 claim、错 citation、条件缺失和 strict 误拒。 | `unsupported_claim_rate`、`repair_success_rate`、`over_refusal_rate`，按 case/claim/domain/risk 分组。 | 默认切换前不能因为新 retrieval/rerank 引入更高 unsupported claim；strict 不能误拒 supported claim。 | P2 | F/G 第一版已验收，默认关闭 |
| 9 | 默认切换策略 | 当前默认不直接切到 `semantic_v2_clean` 或 raw cross-encoder；保持可配置 ablation。 | 先用 v2-native span eval 和 answer eval 证明组合效果，再考虑局部切换。 | retrieval + rerank + answer + latency 综合报告。 | 推荐候选暂定为 `hybrid_rrf + none` 或 `hybrid_rrf + cross_encoder_fused`，但必须以新 eval 结果为准。 | P0 | 待验证 |
| 10 | 跨域覆盖边界 | `semantic_v2_clean` 当前主要覆盖 `ssa` 和 `studentaid`；`irs`、`medicare` 仍主要是 v1 人工卡片。 | 不把 `ssa/studentaid` 的 v2 结论直接推广到 `irs/medicare`。如果要全域切换，需要为 `irs/medicare` 构建对应原文 span 或等价 evidence anchor。 | 按 domain 分别评估，不合并掩盖差异。 | 每个 domain 单独通过验收后再切；没有 v2 evidence anchor 的 domain 保持 v1。 | P1 | 已明确边界 |
| 11 | 多轮上下文依赖样本 | 当前 runtime 的 router 会使用 `query + dialog_history`；答案生成也会拿到 history。retrieval rewrite 在 `adaptive` 模式下遇到 history 时默认不扩展 query，但 eval runner 可以携带 `dialog_history`。 | 不删除上下文依赖轮次，而是拆成两套评测：单轮 eval 只保留 query 自足问题；多轮 eval 保留必要 dialogue history，把当前短回复和历史一起作为输入。 | 单轮：裸 query 的 `span_hit@1/k/mrr`。多轮：带 history 的 `span_hit@1/k/mrr`、answer-level、是否正确利用上下文。 | 上下文依赖样本不能裸评；只有当 eval case 保存了足够 history，并且 gold span 来自当前轮 references，才纳入多轮验收。 | P0 | 新增结论，待落地 |
| 12 | Query 自足性判断 | 当前还没有独立节点判断“当前 query 是否能独立表达检索意图”；短问法、指代、省略和 rewrite 逻辑容易混在一起。 | 新增 `query_sufficiency_check` 节点，按语义槽位判断 query 是否自足：`domain`、`policy_object`、`question_facet`。该节点只判断当前 query 缺什么；是否能从 history 补齐交给后续 `history_resolution_check`。 | node-level eval：覆盖自足 query、依赖历史 query、缺对象但历史可补 query、缺对象且历史不可补 query。 | 不用复杂加权打分作为第一版；判断依据必须可解释并写入 trace；不能因为 query 短就自动认为依赖历史。 | P0 | 审查后保留，拆出 history 判断 |
| 13 | Retrieval repair loop | 已完成 shared helper、classic/LangGraph 接入和 Doc2Dial main/context full eval；默认仍关闭。 | 后续只做 failure slice 和 evidence-quality rule 微调，不回退到架构设计。 | `span_hit@20`、`span_mrr`、history accuracy、wrong history injection、trace 完整率、latency。 | 最多 2-3 次 retrieval attempt；每次 attempt 都必须记录 query、reason、hits、score、next_action；默认启用仍需 owner review。 | P0 | E 阶段已验收，默认关闭 |
| 14 | Claim-level grounding repair loop | 已完成 `audit_only`、`repair`、`strict` 第一版 helper/eval runner/显式 CLI surface；默认仍关闭。 | 下一步补多 claim、多 citation、full retrieved hit context 和 `medicare/irs` 局部 high-risk trial。 | `claim_support_rate`、`citation_entailment_rate`、`unsupported_claim_rate`、`repair_success_rate`、`over_refusal_rate`、latency。 | verifier 不能使用 gold span 做线上判断；repair 不能新增未检索事实；`strict` 模式下 unresolved high-risk policy claim 必须拒答；默认启用前现有 answer-level/review eval 不回归并需要 owner review。 | P1 | F/G 第一版已验收，默认关闭 |
| 15 | Tool failure retry | 当前 `retrieve_knowledge` 更像内部检索动作，不应混同于外部 tool API；真实外部工具失败后的 retry/clarify/fallback 还没系统化。 | 对外部 tool 增加失败分类：retryable、non_retryable、missing_argument、auth_or_permission。只对 retryable 做有限重试；缺参数走澄清；权限/不可用走明确失败说明。 | tool decision eval + failure injection smoke test：超时、临时错误、缺参、权限失败。 | 不允许工具失败后编造结果；retry 次数、错误类型、最终 fallback 都必须写入 trace。 | P2 | 新增设计，待落地 |
| 16 | ReAct-lite planner / actor / observer | 当前 LangGraph 是明确节点编排，不是开放式 ReAct loop；后续如果加入多个 repair loop，需要一个更统一的动作选择结构。 | 在 retrieval/grounding/tool retry 稳定后，再抽象成 ReAct-lite：planner 选择下一步，actor 执行动作，observer 写入 observation，decider 判断 final/retry/clarify/refuse。 | graph variant ablation：固定 DAG vs ReAct-lite；比较答案质量、步数、失败率、trace 可读性。 | 必须有 `max_steps`、allowed actions、停止条件和 trace schema；不能变成无边界 autonomous agent。 | P2 | 新增设计，待落地 |
| 17 | Answer generation SFT | Doc2Dial 可以训练模型基于 `history + question + evidence` 回答，但原始数据不会天然学会本项目的 citation/refusal 格式。 | 先把 SFT 重点放在最终答案生成：输入 query/history/retrieved evidence，输出 grounded answer + citation；负例补充 no-evidence/refusal。 | heldout answer eval、citation support、unsupported claim、格式通过率。 | SFT 模型必须比 base 更稳定遵循证据和引用格式，且不能提高 unsupported claim。 | P1 | 新增训练边界 |
| 18 | DPO 启动条件 | DPO 不适合用来学习基础任务；应在 SFT 已经能稳定完成任务后，用偏好对齐细节行为。 | 只有当 SFT 已经会基于证据回答，但在风格、引用选择、拒答保守性、简洁度、工具过用/少用等方面有成对偏好样本时，再做 DPO。 | pairwise win rate、heldout answer/tool eval、回归检查。 | 不能用 DPO 修补检索失败或基础格式不会的问题；DPO 后必须不退化 retrieval/tool/answer heldout。 | P2 | 新增训练边界 |
| 19 | Tool router SFT v3 | 当前 tool router SFT 是独立 JSON routing decision 任务，输入 query/history/available_tools，输出 `need_tool`、`need_clarification`、`expected_tool`；它不训练答案生成。 | 未来保留 tool router 作为高层分流：`retrieve_policy`、状态查询工具、`no_tool`、handoff、clarify。不要让它直接负责 query rewrite/history repair；这些属于 retrieve path 内部节点。 | tool decision heldout、challenge eval、unnecessary tool call、missed tool call、wrong tool、clarification accuracy。 | tool router 只决定走哪类动作；进入 `retrieve_policy` 后再由 query sufficiency/retrieval repair loop 处理历史补全和重检索。 | P1 | 新增训练边界 |
| 20 | Hybrid RRF 候选池解释 | 当前 `hybrid_rrf` 会先取 BM25 top 20 和 Dense top 20 的并集，最多形成 40 个唯一候选，再按 RRF 分数排序并截断到 `retrieval_top_k=20`；之后再交给 reranker。 | 如果目标是提高 rerank 前覆盖率，可以调大 `bm25_candidate_k` / `dense_candidate_k` / `retrieval_top_k` 做 ablation；另一种可选做法是保留去重并集，让 cross-encoder 对更大的候选池重排，再用 `cross_encoder_fused` 把 cross-encoder 分数与 RRF/检索分加权。 | 比较不同 candidate_k/top_k 下的 `span_hit@k`、`span_mrr`、latency，以及 rerank 后 answer-level 指标。 | 讲述时表述为“RRF 扩大融合前候选来源、提高正确证据进入前 K 的机会”；如果要说“返回更多候选给 cross-encoder”，必须同时说明调大了 rerank 前候选数。 | P0 | 新增解释 |
| 21 | 第一阶段 gold-standard 检索 spec | 现有讨论文档包含 repair loop、SFT、tool router 等远期方向，容易和当前最该先做的检索基础评测混在一起。 | 新增 `docs/rag_gold_standard_retrieval_refactor_spec_zh.md`，把第一阶段范围收敛到：基于 Doc2Dial `references.sp_id` / `id_sp` 构建 gold eval，然后分别比较 chunking、粗召回、rerank。 | 数据构建 audit、chunk ablation、retrieval ablation、rerank ablation，全部使用 `span_hit@1/5/10/20`、`span_mrr`、per-domain breakdown、latency。 | 第一阶段不碰 answer generation、SFT/DPO、tool router、repair loop；Doc2Dial gold 域是 `dmv/ssa/studentaid/va`，当前项目可直接迁移结论的主要是 `ssa/studentaid`，`irs/medicare` 不能冒称 Doc2Dial gold span eval。 | P0 | 已生成 spec |
| 22 | `irs/medicare` 数据来源边界 | 仓库中 `configs/domains/irs.yaml` 和 `configs/domains/medicare.yaml` 指向 `data/knowledge/irs/chunks_v1.jsonl`、`data/knowledge/medicare/chunks_v1.jsonl`；每域当前各 4 条本地 curated chunk，source 指向 `irs.gov` / `medicare.gov` 公开页面，不来自 Doc2Dial 原始数据。 | 后续讲项目时把它们称为“项目扩展的本地政策知识库领域”，不要称为 Doc2Dial 数据集领域；如果要做同等级 gold eval，需要额外构建 span 标注或官方 source anchor。 | 对 `irs/medicare` 使用 curated source-check eval、agent dialogue eval、boundary eval；不使用 Doc2Dial `sp_id` 指标。 | `irs/medicare` 可以参与四域 demo 和 source-check 回归，但不能纳入 Doc2Dial gold span 的 `span_hit@k/MRR` 总表，除非先补齐等价 gold span。 | P0 | 新增边界 |
| 23 | Agent 检索修复链路 | bounded retrieval repair loop 已按 shared helper 落地，并完成 main/context eval 验收。 | 后续只补 failure slice、证据质量规则和默认启用前 owner review。 | 线上看 evidence weak signals 和 trace；离线用 gold span eval 测 `span_hit@k/MRR`，另做上下文依赖样本 eval。 | 第一版最多 3 次 retrieval attempt；history 只补缺失槽位，rewrite 只处理术语不匹配；每一步必须写 trace，不做开放式无限 ReAct。 | P0 | E 阶段已验收，默认关闭 |

## 当前工作假设

1. `span_id` / `id_sp` 是原始 Doc2Dial 文档里的证据坐标。
2. `span_ids` 是我们生成 chunk 后记录的原始 span 覆盖列表。
3. v2/span 体系更适合客观检索评测，但当前默认仍应保持保守，直到 v2-native eval 通过。
4. 对话数据更适合生成真实用户 query 和 gold span eval，不适合作为主要事实知识 chunk。
5. answer-level 指标不是完全客观指标，需要 checklist、规则、judge 或人工复核配合。
6. 上下文依赖的用户轮次可以做评测，但必须带上必要 `dialog_history`；不能把 `yes/no/a` 或省略指代的短回复单独当作裸 query 评测。
7. Query 自足性判断和 history 补全判断应拆成两个节点：前者只看当前 query，后者才读取 history。
8. SFT 任务要按阶段拆开：答案生成 SFT 学 grounded answer；tool router SFT 学 JSON 路由决策；不要把两者混成一个训练目标。
9. DPO 应在 SFT 已具备基础能力后使用，用来优化偏好选择，而不是替代 SFT 学会基础格式或检索能力。

## Query 自足性判断原则

这里不建议先做复杂加权打分器。更有意义的判断原则是：

> 不看历史，只看当前 query，系统能不能知道“查哪个政策对象的哪个方面”？

第一版用三个语义槽位判断：

| 槽位 | 含义 | 例子 |
|---|---|---|
| `domain` | 问题属于哪个政策域 | `studentaid`、`ssa`、`irs`、`medicare` |
| `policy_object` | 要查的政策对象 | `Pell Grant`、`IDR`、`SSI`、`Medicare Part B` |
| `question_facet` | 用户问的是对象的哪个方面 | 资格、罚金、截止日期、申请方式、金额、状态 |

判断逻辑：

1. 如果当前 query 有明确 `policy_object` 和 `question_facet`，先按当前 query 直接检索，不取历史。
2. 如果当前 query 只有 `question_facet`，缺少 `policy_object`，再看最近历史是否能补出对象；能补才取历史。
3. 如果当前 query 有 `policy_object`，但检索效果差，优先进入 query rewrite，而不是先取历史。
4. 如果当前 query 有“这个、那个、刚才、上面、它、那这个”等指代词，只说明可能依赖历史；还需要确认历史能补齐缺失槽位。
5. 如果当前 query 不自足，历史也不能补齐，应该走澄清，而不是强行 rewrite。

`query_sufficiency_check` 节点建议输出：

```json
{
  "is_standalone": false,
  "recognized_slots": {
    "domain": "medicare",
    "policy_object": null,
    "question_facet": "penalty"
  },
  "missing_slots": ["policy_object"],
  "history_needed": true,
  "next_action": "history_resolution_check",
  "reason": "当前 query 只表达了罚金这个 facet，但没有说明是哪一个政策对象。"
}
```

这个节点只负责判断当前问题是否自足，不负责改写 query，也不直接生成答案。它也不应该直接断言 `history_can_resolve`；是否能从历史里补齐对象，要由读取 history 的 `history_resolution_check` 判断。

## Retrieval Repair Loop 工作流

目标不是无限自动修复，而是在证据不足时按最小假设逐步补救：

```text
original_query
-> retrieve_current_query
-> evaluate_retrieval_evidence
-> 如果证据足够：draft_answer
-> 如果证据不足：query_sufficiency_check
-> 如果缺历史：history_resolution_check
-> 如果 history 可补：fetch_relevant_history
-> contextualize_query
-> retrieve_contextual_query
-> evaluate_retrieval_evidence
-> 如果仍不足：query_rewrite
-> retrieve_rewritten_query
-> evaluate_retrieval_evidence
-> 如果仍不足且缺用户信息：clarify
-> 如果仍不足且知识库无来源：no_evidence_refusal
```

核心约束：

1. Retrieval repair loop 只在 tool policy 已经决定需要 `retrieve_knowledge` 后运行；外部工具缺参数、no-tool 请求、明显需要人工/外部状态的任务不应硬进 retrieval。
2. 当前 query 永远先检索一次，避免一开始就被 history 或 rewrite 带偏。
3. history 只用于补齐缺失槽位，不把整段历史无脑塞进 query。
4. query rewrite 解决“表达方式和知识库术语不匹配”，不负责补历史。
5. clarify 只在缺用户条件或缺必要对象时使用；如果问题清楚但知识库没有来源，必须拒答。
6. 每次检索尝试都写入 `trace.retrieval_attempts`，包括 query、触发原因、top hits、score、是否通过 evidence check。
7. loop 必须有上限，建议第一版最多 3 次 retrieval attempt：当前 query、contextual query、rewritten query。
8. runtime 的 `evaluate_retrieval_evidence` 不能依赖 gold span；gold span 只用于离线 eval。线上判断要用 raw evidence score、top hit 稳定性、domain/object 词项覆盖、citation/claim 支撑预检查等弱信号组合。

建议的 `AgentState` 字段：

```text
original_query
current_query
dialog_history
query_sufficiency
history_context
contextualized_query
rewritten_query
retrieval_attempts
retrieved_docs
evidence_status
needs_clarification
clarification_question
no_evidence_reason
trace
```

## 后续 Loop 建设顺序

建议不要一次性把所有 loop 都塞进去。按下面顺序做，每一步都保留可关闭开关和独立 eval：

1. **Query 自足性判断**
   - 先把“当前 query 是否能独立检索”变成独立 node。
   - 先用槽位完整性和少量规则，不先引入 LLM judge。
   - 产物：`query_sufficiency_check` node、node-level eval、trace。

2. **Retrieval repair loop**
   - 接入当前 query 检索、history contextualization、query rewrite、clarify/refuse。
   - 这一步只改检索前后的控制流，不改 chunking、rerank、answer generator。
   - 产物：loop graph variant、retrieval attempt trace、多轮上下文 eval。

3. **Grounding repair loop**
   - 在答案生成后检查 claim 是否被 citation 支持。
   - 不支持时只基于已检索证据修正答案，再验证一次。
   - 产物：claim-level grounding report、answer-level eval、unsupported claim 降低情况。

4. **Tool failure retry**
   - 只针对真正外部 tool API，不把内部 retrieval 当外部工具。
   - 先做失败分类，再做有限 retry、clarify 或明确失败说明。
   - 产物：failure injection test、tool trace、retry 上限。

5. **ReAct-lite planner / actor / observer**
   - 等前面几个 loop 稳定后，再把动作选择抽象出来。
   - planner 只在有限动作集合里选择，不做开放式自主规划。
   - actor 执行动作，observer 记录 observation，decider 判断 final/retry/clarify/refuse。
   - 产物：固定 DAG 和 ReAct-lite graph variant 对照评测。

最终目标是让 Agent 从“固定单次 RAG 链路”演进成“有边界的可解释修复链路”，而不是做一个无上限、不可测试的通用 ReAct agent。

## Tool Router 后的 ReAct-lite 流程图

这里的 `tool_router` 可以理解为一个轻量 planner：先根据当前 query、history 和可用工具做 reason，再选择一个 action。第一版先不放独立 domain router，domain 判断可以交给后续检索/召回路径或知识库 metadata 处理。

`IG` 指 `Information Gathering / Context Assembly`，也就是把可用上下文整理成答案生成可用的输入。政策检索结果、申请状态工具结果、loan servicer 工具结果、已有上下文总结，都应该先变成结构化 observation，再进入 IG，而不是每个工具直接各自生成最终答案。

```mermaid
flowchart TD
    A["User query + dialog_history"] --> TR["Tool Router Reason<br/>query + history + available_tools"]
    TR --> AD{"Action decision"}

    AD -->|retrieve_policy| R0["RAG Retrieval Path"]
    AD -->|query_application_status| APP["Application Status Tool"]
    AD -->|query_loan_servicer_status| LOAN["Loan Servicer Tool"]
    AD -->|no_tool_existing_context| CTX["Use existing context"]
    AD -->|handoff_human_support| HAND["Human handoff"]
    AD -->|missing required argument| CLARIFY["Clarification question"]

    APP --> APP_RES{"Tool result"}
    LOAN --> LOAN_RES{"Tool result"}
    APP_RES -->|success| APP_OBS["Tool observation<br/>application status facts"]
    LOAN_RES -->|success| LOAN_OBS["Tool observation<br/>loan/servicer facts"]
    APP_RES -->|missing argument| CLARIFY
    LOAN_RES -->|missing argument| CLARIFY
    APP_RES -->|retryable failure| APP_RETRY["limited retry"]
    LOAN_RES -->|retryable failure| LOAN_RETRY["limited retry"]
    APP_RETRY --> APP_RES
    LOAN_RETRY --> LOAN_RES
    APP_RES -->|non-retryable failure| TOOL_FAIL["Clear tool failure response"]
    LOAN_RES -->|non-retryable failure| TOOL_FAIL

    R0 --> R1["retrieve_current_query"]
    R1 --> E1["evaluate_retrieval_evidence"]
    E1 -->|enough evidence| RET_OBS["Retrieval observation<br/>hits + citations + scores"]
    E1 -->|not enough evidence| QS["query_sufficiency_check"]

    QS -->|standalone but term mismatch| RW["query_rewrite"]
    QS -->|missing object/facet| HR["history_resolution_check"]
    QS -->|clear query but no source| NOE["no_evidence_refusal"]

    HR -->|history can resolve| CQ["contextualize_query"]
    HR -->|history cannot resolve| CLARIFY
    CQ --> R2["retrieve_contextual_query"]
    RW --> R3["retrieve_rewritten_query"]
    R2 --> E2["evaluate_retrieval_evidence"]
    R3 --> E2
    E2 -->|enough evidence| RET_OBS
    E2 -->|still missing user/object info| CLARIFY
    E2 -->|still no source| NOE

    CTX --> IG["IG / Context Assembly<br/>query + history + observations"]
    APP_OBS --> IG
    LOAN_OBS --> IG
    RET_OBS --> IG

    IG --> GEN["Answer Generation<br/>grounded by assembled context"]
    GEN --> GV["grounding_verify"]
    GV -->|supported| FINAL["Final answer + citations / tool provenance"]
    GV -->|unsupported claims| REVISE["revise_from_evidence_or_tool_observation"]
    REVISE --> GV2["grounding_verify again"]
    GV2 -->|supported| FINAL
    GV2 -->|still unsupported| NOE
```

这个结构可以算一个简单的 ReAct-lite：

| ReAct 概念 | 在本项目里的对应物 |
|---|---|
| Reason | `tool_router` 的路由理由、`query_sufficiency_check`、`history_resolution_check`、`evaluate_retrieval_evidence`、`grounding_verify` |
| Action | `retrieve_policy`、状态查询工具、`query_rewrite`、`contextualize_query`、`clarify`、`refuse`、`handoff` |
| Observation | retrieval hits、tool result、evidence score、tool status facts、citation support、verifier result |
| Stop condition | final answer、clarification、no-evidence refusal、handoff、clear tool failure response |

边界：

1. 第一版不做开放式 ReAct，不允许模型自由发明 action。
2. action 必须来自固定集合。
3. 每条路径都有 `max_steps` 或 retry 上限。
4. 第一版入口先是 `tool_router`，不再把 domain router 放在最前面。
5. `tool_router` 只做高层动作选择；进入 `retrieve_policy` 后，RAG repair loop 才处理 query/history/rewrite。
6. 状态查询类工具的成功结果不要绕过上下文构建，应先进入 IG，作为 answer generation 的结构化 observation。
7. 所有 reason/action/observation 都必须写入 trace，方便 eval 和回归。
