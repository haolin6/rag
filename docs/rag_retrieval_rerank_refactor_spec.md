# RAG 召回与精排改造 Spec

## 目标

这份 spec 用来约束接下来对当前 Agent/RAG demo 的改造。目标不是推倒重写，而是把 RAG 链路里几个已经暴露出来的问题拆清楚：哪些是 eval 问题，哪些是 chunking 问题，哪些是粗召回问题，哪些是 rerank/精排问题，哪些是工程化索引问题。

每次修改都必须是单模块修改。也就是说，改粗召回时不能顺手改答案生成；改 rerank 时不能顺手改 chunking；改 eval 时不能为了某个方法好看而改标签。

## 当前 RAG 链路

当前整体流程可以理解为：

```text
用户问题
-> domain router
-> tool policy
-> query expansion / rewrite
-> retrieval 粗召回
-> rerank 精排
-> no-evidence gate 检索不到拒答
-> draft answer
-> grounding verification
-> review loop
-> final answer + trace
```

当前相关默认配置：

- 粗召回 backend：`hybrid`
- dense embedding 模型：`models/bge-small-zh-v1.5`
- rerank backend：`cross-encoder`
- cross-encoder 模型：`models/bge-reranker-base`
- domain 默认知识库仍然指向 `data/knowledge/*/chunks_v1.jsonl`
- retrieval top-k：`20`

几个容易混的概念：

- chunking：把原始文档切成 chunk。
- TF-IDF / BM25 / dense cosine / hybrid retrieval：检索和打分方法。
- rerank：对粗召回出来的候选 chunk 再排序。
- cross-encoder score：排序分数，不是经过校准的“相关概率”。

## 全局约束

- 不重写整个 RAG 系统。
- 修改 retrieval 或 rerank 时，不改 domain routing。
- 修改 chunking、retrieval 或 rerank 时，不改 answer generation。
- 不用 reranker 分数单独决定是否拒答。
- 每个改动都要保留旧路径，方便 ablation 对比。
- 每个模块改动必须有对应的测试或 eval。
- 任何“效果变好”的说法都必须有 `reports/` 下的报告支撑。
- 如果某个模块没有在目标指标上变好，只能保留为可配置选项，不能说成默认升级。

## Eval 数据集生成与治理规范

### 当前 eval 集的来源现状

当前 `data/eval/` 下的测试集主要是本地 curated JSONL：

- router 类：手写四域路由与 fallback 边界样例。
- agent dialogue 类：手写或 assistant-assisted 的端到端用户问题样例。
- tool decision 类：围绕工具调用 / 不调用 / 澄清 / 个人状态查询边界构造的策略样例。
- retrieval semantic 类：人工指定 `doc_title / section / span_ids / keywords` 的 anchor retrieval 样例。
- review loop 类：为了测试 deterministic reviewer override 而构造的样例。
- preference / heldout 类：用于训练或回答质量方向验证的小规模本地评测集。

这些 eval 不是线上真实用户日志抽样，也不是自动从生产数据生成。  
因此后续讨论和面试表述必须说清楚：当前是小规模、人工设计 / assistant-assisted source-check 的本地评测集，用于工程回归和 ablation，不代表大规模真实分布。

### 新规范的适用范围

下面的生成规范从现在开始约束所有新增或重做的正式 RAG 相关 eval。

不能倒推声称历史 eval 全部按这套流程生成。已有历史 eval 属于 legacy curated eval，除非完成补充审计，否则只能按原有 schema 和报告边界使用。

适用范围：

- 新增 `retrieval_natural_question_eval`
- 新增 `query_rewrite_eval`
- 新增 `answer_level_eval`
- 后续重做的 `retrieval_anchor_eval`
- 后续重做的 agent dialogue / boundary / no-evidence eval

历史 eval 的处理方式：

- 保留原文件，不为了符合新规范随意改标签。
- 可以补充 schema、source_basis、label_method、created_by、generation_method 等 provenance 字段。
- 可以新增 audit report 标记哪些 case 已完成 source-check。
- 没完成 provenance backfill 的历史 eval，不能用来声称“严格按新 eval 生成 SOP 构建”。

### 总原则

新增 eval 数据集时，必须先写清楚它测什么，不允许一个 eval 同时承担所有目标。

每个 eval 集必须明确属于以下一种或几种类型：

- `router_eval`：测 domain routing / fallback。
- `tool_policy_eval`：测是否调用工具、调用哪个工具、是否需要澄清。
- `retrieval_anchor_eval`：测是否召回指定来源锚点。
- `retrieval_natural_question_eval`：测真实用户问题下是否召回可回答证据。
- `query_rewrite_eval`：测 query rewrite 是否保留意图并改善 retrieval。
- `answer_level_eval`：测最终 RAG 回答是否有引用、被证据支持、覆盖意图、拒答正确。
- `review_loop_eval`：测 review / override 是否能发现并修正问题。

### 每条 eval case 必须记录的元信息

新增 eval case 时，建议统一加入以下字段：

- `id`
- `eval_type`
- `domain`
- `query`
- `dialog_history`
- `source_basis`
- `label_method`
- `created_by`
- `created_at`
- `split`
- `difficulty`
- `case_category`
- `notes`

字段含义：

- `source_basis`：标签依据来自哪里，例如官方文档、chunk id、schema、人工设计边界。
- `label_method`：标签如何得到，例如 `manual_source_check`、`assistant_assisted_source_check`、`synthetic_boundary_case`。
- `created_by`：可以写 `human`、`assistant_assisted`、`script_generated_then_reviewed`。
- `split`：建议至少区分 `dev`、`heldout`、`challenge`。
- `case_category`：例如 `answerable`、`no_evidence`、`cross_domain`、`ambiguous`、`misleading_keyword`、`short_query`。

### 生成流程

新增数据集时必须按 source-first 流程生成，不能直接从模型回答或当前 retriever 输出反推标签。

```text
确定 eval 目标
-> 定义 schema
-> 选 source anchors / boundary anchors
-> 生成自然用户 query 候选
-> 绑定 expected fields
-> 做 source-check 标签复核
-> 做 schema validation
-> 做 duplicate / leakage check
-> 冻结 split 和版本
-> 跑 baseline
-> 写报告
```

### 具体生成链路

后续新增 RAG 相关 eval 时，默认采用下面这条链路：

```text
1. 选目标能力
2. 选证据锚点或边界锚点
3. 必须由 Codex/assistant 阅读知识库，并结合覆盖矩阵生成真实用户问法候选
4. 用规则覆盖矩阵审计缺口
5. 必须由 Codex/assistant 根据缺口补写自然问法或边界问法
6. 对每条候选做 source-check
7. 写入 expected fields 和 provenance 字段
8. 去重、查泄漏、冻结 split
9. 跑 baseline，输出 per-case 结果
```

每一步的约束如下。

**1. 选目标能力**

先明确这个 eval 到底测什么，例如：

- natural question retrieval 是否召回可回答证据。
- query rewrite 是否保留意图并提升 retrieval。
- answer-level eval 是否能检测引用、grounding、拒答、unsupported claims。

如果目标不清楚，不允许开始造 case。

**2. 选证据锚点或边界锚点**

可回答 case 必须先选来源，再造问题：

- 官方 source URL。
- 本地 chunk id。
- 文档 title。
- section。
- span_ids。
- required facts。
- forbidden facts。

不可回答 / 跨域 / ambiguous case 也要有边界锚点：

- 为什么不该回答。
- 应该 fallback 还是 clarify。
- 哪些 domain 被混在一起。
- 哪些 misleading keywords 可能误导系统。

**3. 由 Codex/assistant 阅读知识库并结合覆盖矩阵生成真实用户问法候选**

对于以下 eval，必须主要由 Codex/assistant 阅读知识库后生成 query 候选：

- `retrieval_natural_question_eval`
- `query_rewrite_eval`
- `answer_level_eval`

原因是代码模板容易生成过于规整的句子，不像真实用户。  
Codex/assistant 生成时必须遵守：

- 先读 source anchor，再写用户问题。
- 每个 source anchor 生成 2 到 5 个不同问法候选。
- 覆盖中文、英文、中英混合、口语、省略、误解、短问法。
- 对 `no_evidence`、`cross_domain`、`missing_id`、`misleading_keyword` 等边界类型，也由 Codex/assistant 根据边界说明生成真实用户问法。
- 不直接生成最终标签，只生成候选 query 和候选意图说明。

硬约束：

- `retrieval_natural_question_eval`、`query_rewrite_eval`、`answer_level_eval` 的正式 case 必须全部由 Codex/assistant 阅读 source / boundary anchor 后写出自然 query。
- 规则只能规定覆盖矩阵和校验条件，不能批量替代自然 query 生成。
- 如果某批数据主要由模板拼接生成，不能命名为正式 v1，只能作为 `synthetic_smoke`。

示例：

```text
source anchor: Medicare Part B late enrollment penalty
模板式 query: What is Medicare Part B late enrollment penalty?
更真实 query: 我 65 岁那会儿没办 Part B，现在才想补，会不会每个月都多交钱？
```

**4. 规则覆盖矩阵只做审计和约束，不直接替代自然问法生成**

代码规则和模板只用于：

- 补齐每个 domain 的数量。
- 系统性构造跨域组合。
- 检查 `no_evidence` / `cross_domain` / `misleading_keyword` / `missing_id` 等边界类型是否覆盖。
- 做 duplicate check。
- 做 schema validation。

强约束：

- 规则可以指出缺了哪些覆盖格子，但缺口本身仍然必须由 Codex/assistant 写成自然用户问法。
- 对正式 `retrieval_natural_question_eval`、`query_rewrite_eval`、`answer_level_eval`，不得用模板拼接 case 代替 Codex/assistant 生成。
- 如果确实需要规则直接生成极小 smoke case，必须命名为 `synthetic_smoke`，不能作为正式 dev / heldout / challenge。
- 如果使用规则矩阵补齐覆盖，必须在 `notes` 里写清楚对应的 coverage cell。

**5. 根据覆盖缺口补写 case**

当 coverage audit 发现缺口时，不允许直接用模板填充正式 eval。  
正确流程是：

```text
发现缺口
-> 回到对应 source anchor 或 boundary anchor
-> Codex/assistant 重新生成自然问法
-> source-check
-> 写入 provenance
```

例如缺少 `medicare + misleading_keyword`，不能直接模板生成：

```text
Does Medicare cover <random item>?
```

而应由 Codex/assistant 写成更真实的用户表达：

```text
我在网上看到 Medicare refund 这个词，那我网购退款被商家拖着不处理，是不是也能找 Medicare？
```

**6. Source-check 标签复核**

每条候选 query 写入 eval 前，必须做 source-check：

- 可回答 case：确认 expected source 真的能支持 expected facts。
- retrieval case：确认 acceptable source / section / keywords 来自知识库。
- query rewrite case：确认 expected rewrite terms 是有助检索的 domain terms，而不是模型臆造词。
- answer-level case：确认 required / forbidden answer keywords 来自证据或边界规则。
- no-evidence case：确认当前知识库确实没有足够证据回答，或者问题超出 domain。

如果 source-check 做不到，这条 case 只能进草稿，不能进正式 eval。

**7. 写入 expected fields 和 provenance 字段**

正式 JSONL 必须写入：

- `source_basis`
- `label_method`
- `created_by`
- `generation_method`
- `split`
- `case_category`
- `notes`

推荐取值：

```text
created_by=assistant_assisted
label_method=assistant_generated_query_manual_source_check
generation_method=assistant_source_grounded
source_basis=chunk:<chunk_id> / url:<source_url> / boundary:<reason>
```

如果是覆盖矩阵触发后补写的边界 case，写：

```text
created_by=assistant_assisted
label_method=assistant_generated_boundary_case_source_check
generation_method=assistant_boundary_source_grounded
source_basis=boundary:<reason>
```

**8. 去重、查泄漏、冻结 split**

写入正式 eval 前必须检查：

- `id` 唯一。
- query 文本不能重复。
- 同一 source anchor 不能在 heldout 中出现过多近似问法。
- heldout 不能和 train/dev 高度相似。
- 不能因为某个方法失败就改 heldout 标签。

冻结后，只有两种情况可以改：

- 标签确实和 source 不一致。
- schema 字段缺失或格式错误。

不能因为某个模型或检索方法表现差而改标签。

**9. 跑 baseline 并输出 per-case 报告**

每个新 eval 集冻结后，先跑当前 baseline。  
报告必须包括：

- 总指标。
- 每条 case 的预测。
- 每条 case 的 pass/fail。
- 失败原因。
- top hits / citations / trace。

没有 baseline 报告的数据集不能用于声明质量改进。

### 生成方式优先级

不同 eval 类型的默认生成方式如下：

| Eval 类型 | 默认生成方式 | 允许辅助方式 | 禁止事项 |
|---|---|---|---|
| `retrieval_anchor_eval` | 先选 source anchor，再构造关键词或短 query | 规则生成覆盖面 | 不能说成真实用户问题 eval |
| `retrieval_natural_question_eval` | Codex/assistant 读 source 后生成真实用户问法 | 规则覆盖矩阵审计缺口 | 不能只用模板批量生成 |
| `query_rewrite_eval` | Codex/assistant 构造短问法、口语、省略、混合语言 query | 规则覆盖矩阵检查拼写/缩写/省略类型是否齐全 | 不能让 rewrite 模型自己定义 expected terms；不能模板替代自然问法 |
| `answer_level_eval` | Codex/assistant 读 source / boundary anchor 后生成用户问题和期望行为草案，再 source-check | 规则覆盖矩阵检查 no-evidence / cross-domain / misleading keyword 是否齐全 | 不能用模型回答当 gold answer；不能模板替代自然问法 |
| `tool_policy_eval` | 规则覆盖工具边界，Codex/assistant 写自然问法 | 规则矩阵审计工具类型覆盖 | 不能跳过人工/assistant source-check |
| `review_loop_eval` | 根据已知坏答案模式构造 draft override | 规则生成 unsupported claim 类型 | 不能把 reviewer 输出当 gold 标签 |

### 生成方式审计

每个正式 eval 集必须输出一份 generation audit，记录不同生成方式的占比：

```text
assistant_source_grounded_count
assistant_boundary_source_grounded_count
template_or_script_smoke_count
manual_added_count
```

验收标准：

- `retrieval_natural_question_eval`、`query_rewrite_eval`、`answer_level_eval` 中，正式 case 必须全部来自 `assistant_source_grounded` 或 `assistant_boundary_source_grounded`。
- `template_or_script_smoke_count` 只能出现在 `synthetic_smoke`，不能进入正式 dev / heldout / challenge。
- 所有正式 case 必须有 `source_basis`。
- 如果不满足上述规则，数据集只能标记为 `synthetic_smoke`，不能作为正式 dev / heldout / challenge。

### Query 构造规则

不同 eval 的 query 构造方式不同：

1. **anchor retrieval eval**
   - 可以使用关键词式 query。
   - 必须绑定明确的 `doc_title / section / span_ids / keywords`。
   - 不能把它说成真实用户问题 eval。

2. **natural question retrieval eval**
   - query 必须像真实用户会问的话。
   - 应覆盖中文、英文、中英混合、短问法、口语问法。
   - expected label 应该允许多个可接受来源，而不是只允许唯一 chunk。

3. **query rewrite eval**
   - query 应该故意包含短问法、别名、口语、省略、拼写错误或中英混合。
   - 标签重点不是最终答案，而是 rewrite 是否保留意图、是否加入有用检索词、是否加入 forbidden terms。

4. **answer-level eval**
   - query 应该覆盖真实可回答问题、检索不到问题、跨域问题、误导关键词问题。
   - 标签必须包含 expected behavior、required citations、required / forbidden answer keywords。

### 覆盖要求

RAG 相关新 eval 至少覆盖：

- 四个 domain：`studentaid`、`ssa`、`irs`、`medicare`。
- 正常可回答问题。
- 检索不到必须拒答的问题。
- 跨 domain / ambiguous 问题。
- misleading keyword 问题。
- 短问法 / 口语问法。
- 中英混合问法。

样本量建议分层：

- smoke：每个新模块先 10 条左右，验证 runner 和 schema。
- dev：20 到 30 条，用于调参和 ablation。
- heldout：至少 30 条，调参后只跑，不参与修改决策。
- challenge：专门收集失败和边界 case，不追求高分，只用于暴露问题。

### 防止数据泄漏和指标迎合

- 训练集、dev 集、heldout 集必须分开。
- 不能把 heldout 失败样例改成训练样例后继续声称 heldout 指标。
- 不能根据某个方法的输出反向修改 expected label。
- LLM-assisted 生成 case 可以用，但标签必须经过 source check。
- retrieval eval 的 expected source 必须来自文档或知识库本身，不能来自当前 retriever 的 top hit。
- answer-level eval 的 required / forbidden keywords 必须来自政策事实和边界规则，不能来自某次模型回答。

### 测试 / 验收

每新增一个 eval 集，至少要有：

- schema 文件。
- JSONL 格式校验。
- 必填字段校验。
- case id 唯一性校验。
- split 字段校验。
- source_basis 非空校验。
- baseline runner 能跑通。
- per-case details 输出。

验收标准：

- eval 数据集能独立解释“它测什么、不测什么”。
- 每条 case 能追溯标签依据。
- 报告里能看到总指标和失败 case。
- 如果是 assistant-assisted case，最终结论不能说成独立人工专家评测。

## 模块 0：结构化日志与实验记录

### 当前问题

当前系统已经有 `log_runs`、`log_dir` 和 runtime log 的基础能力，但它还没有被明确作为后续 RAG 模块改造的统一观测层。

当前缺点：

- 不同 eval / runner 的输出格式不完全统一。
- 每次实验的 config、query rewrite、retrieval hits、rerank scores、grounding result、final answer 不一定都在同一份结构化记录里。
- 后续改 chunking、retrieval、rerank、query rewrite 时，如果没有统一日志，失败 case 难以复盘。

### 修改约束

- 只增强日志和实验记录，不改变业务判断结果。
- 不改 retrieval 排序逻辑。
- 不改 rerank 分数。
- 不改 answer generation。
- 日志默认可以关闭，避免影响普通 demo 运行。
- 日志里不能记录敏感个人信息；当前 demo 里如果出现用户输入，按原文记录前要保留后续脱敏扩展点。

### 修改方案

把结构化日志作为后续所有模块改造的第一步。

统一每次 RAG run 的日志 schema，至少包含：

- `run_id`
- `timestamp`
- `runtime_config`
- `domain_config`
- `original_query`
- `rewritten_query`
- `query_rewrite_backend`
- `query_expansions`
- `retrieval_backend`
- `retrieval_top_k`
- `raw_retrieval_hits`
- `rerank_backend`
- `reranked_hits`
- `score_distribution`
- `no_evidence_decision`
- `draft_answer`
- `citations`
- `grounding_result`
- `review_result`
- `final_answer`
- `trace`

日志建议落盘到：

```text
reports/runtime_logs/
reports/experiments/
```

其中：

- `runtime_logs/` 保存单次 chat / API 调用。
- `experiments/` 保存 eval / ablation 的汇总和 per-case 结果。

### 为什么要这样改

后面每个模块都会做 before / after 对比。结构化日志是排查“为什么变好或变差”的基础。  
如果没有统一日志，后面只能看最终指标，很难定位是 query rewrite 改坏了、粗召回没召回、rerank 排错了，还是 grounding 拒掉了。

### 测试 / Eval

新增日志 smoke test：

- 开启 `log_runs=true`。
- 跑一条可以正常回答的 query。
- 跑一条 no-evidence refusal query。
- 检查日志文件落盘。
- 检查日志 JSON 能被解析。
- 检查必需字段存在。

验收标准：

- 日志开启时，每次 run 产生一份结构化 JSON。
- 日志关闭时，不影响原有 CLI / Web / eval 输出。
- 日志中必须能看到 query rewrite、retrieval、rerank、grounding、final answer 的关键中间结果。

禁止触碰：

- chunking
- retrieval ranking
- rerank scoring
- answer generation
- domain router

## 模块 1：Eval 数据集

### 当前问题

现在的 `data/eval/retrieval_semantic_v2_eval.jsonl` 更像一个 anchor retrieval eval。里面的 query 经常是关键词串，例如：

```text
income driven repayment lower monthly payment IDR plan federal student loans
```

这不像真实用户问题，更像检索关键词。它的主要作用是检查系统有没有召回指定的 `doc_title / section / span_ids`。

当前缺点：

- 它奖励“召回指定 span”，不一定奖励“最适合回答用户问题的 chunk”。
- 当 cross-encoder 选择了更像答案的 chunk，但不是标注的 exact anchor 时，指标会变差。
- 它不能单独决定哪个 reranker 更好。

### 修改约束

- 不删除现有 anchor eval。
- 不为了某个检索方法好看而改现有标签。
- 不把 anchor eval 当成唯一 rerank 质量指标。

### 修改方案

新增一套真实用户问题型 retrieval eval：

```text
data/eval/retrieval_natural_question_v1.jsonl
```

每条 case 建议包含：

- `id`
- `domain`
- `query`
- `expected_answer_intent`
- `acceptable_doc_title_contains_any`
- `acceptable_section_contains_any`
- `required_answer_keywords_any`
- `required_answer_keywords_all`
- `top_k`
- `notes`

query 必须写成真实用户会问的问题，例如：

```text
IDR 是什么？它能不能降低我的联邦学生贷款月供？
```

### 为什么要这样改

要把两个目标分开：

- anchor eval：是否召回了人工指定的来源锚点。
- natural question eval：是否召回了能回答真实用户问题的证据。

如果不分开，rerank 的优化目标会混乱。

### 测试 / Eval

新增或扩展 eval runner，同时输出：

- `anchor_hit_at_1`
- `anchor_hit_at_k`
- `anchor_mrr`
- `natural_answerable_hit_at_1`
- `natural_answerable_hit_at_k`
- `natural_mrr`

验收标准：

- anchor eval 的 top-k 召回不能坏掉。
- natural question eval 能比较 `none`、`lexical`、`cross-encoder`。
- 报告里必须有 per-case top hits，方便人工看失败样例。

禁止触碰：

- `src/runtime/router.py`
- answer generator
- review loop

## 模块 2：Chunking / 知识库来源

### 当前问题

当前默认 domain config 仍然指向：

```text
data/knowledge/*/chunks_v1.jsonl
```

之前做过 semantic v2 chunking，也做过相关 eval，但它还没有正式切到默认 runtime。

当前缺点：

- 默认运行时和 semantic v2 eval 用的知识库不完全一致。
- 容易误以为系统默认已经用上 semantic v2 chunk。
- v1 chunk 不一定都对应完整语义单元。

### 修改约束

- 切换 chunk source 时，不改 retrieval 逻辑。
- 切换 chunk source 时，不改 rerank 逻辑。
- 不改 domain routing。
- 不改 answer generation。
- 旧的 `chunks_v1.jsonl` 必须保留，方便回滚和 ablation。

### 修改方案

增加显式知识库版本切换。可以用配置项：

```yaml
knowledge_variant: v1 | semantic_v2_clean
```

也可以加一套独立 domain config：

```text
configs/domains_semantic_v2/*.yaml
```

然后同一套 retrieval eval 分别跑 v1 和 semantic v2 clean。

### 为什么要这样改

chunking 会改变检索问题本身。必须先单独验证 chunk source 的影响，再去调 BM25、dense retrieval 或 rerank。

### 测试 / Eval

分别测试：

- `chunks_v1`
- `chunks_doc2dial_semantic_v2_clean`

指标：

- hit@1
- hit@k
- MRR
- 平均 chunk token 数
- 过短 chunk 数量
- 纯问题 chunk 数量
- navigation-only chunk 数量

验收标准：

- semantic v2 不能降低 top-k evidence coverage。
- semantic v2 应该减少 navigation-only、question-only 这类坏 chunk。
- 如果要切默认知识库，必须有 v1 vs v2 对比报告。

禁止触碰：

- `src/rag/reranker.py`
- `src/runtime/langgraph_flow.py`
- response generation

## 模块 3：粗召回 Retrieval

### 当前问题

当前粗召回已经是 hybrid：

```text
BM25 top20 + dense cosine top20 -> RRF merge -> top20
```

这比单一路径更稳，但仍然是 demo 级本地实现。

当前缺点：

- BM25 候选数、dense 候选数和最终 `top_k` 绑在一起。
- 没有单独的 `candidate_k`。
- dense 检索是在内存里对所有 chunk 算 cosine similarity。
- 小 demo 可用，但不是生产级检索服务。

### 修改约束

- 改粗召回时，不改 reranker 分数。
- 不改 answer generation。
- 不要求默认 demo 依赖外部服务。
- 保留 `tfidf`、`sentence-transformers`、`hybrid` 三种模式。

### 修改方案

保留当前 hybrid 作为基线。

如果需要扩大候选，可以新增可选配置：

```yaml
retrieval_top_k: 20
bm25_candidate_k: 20
dense_candidate_k: 20
rrf_rank_constant: 60
```

如果加入 `candidate_k`，默认值必须等于 `retrieval_top_k`，避免破坏当前调用方。

### 为什么要这样改

粗召回的目标是尽量把可能相关的证据放进候选集。候选集越合理，rerank 才有机会工作。  
把 candidate generation 和最终 top-k 分开，可以让 rerank 看到更宽的候选，而不改变下游接口。

### 测试 / Eval

新增粗召回 ablation：

- `tfidf`
- `bm25_only`
- `dense_only`
- `hybrid_rrf`

指标：

- hit@1
- hit@5
- hit@20
- MRR
- per-domain breakdown

验收标准：

- hybrid 的 top-k coverage 应该不低于单路 baseline。
- 如果 hybrid 在某个 domain 变差，必须保留可配置开关，并输出失败 case。

禁止触碰：

- cross-encoder 代码
- grounding verification
- LangGraph graph 结构

## 模块 4：Rerank / Cross-Encoder 精排

### 当前问题

cross-encoder 当前会对粗召回 top20 重新排序，并把 `sigmoid(logit)` 写成 hit score。

观察到的问题：

- top20 候选里很多分数会接近 `1.0`。
- 这些分数不是校准过的概率。
- cross-encoder 可能把“更像答案”的 chunk 排到前面，但这个 chunk 不一定是 anchor eval 标注的 exact span。

这不说明 cross-encoder 不能重排序。它可以重排序。问题是它的分数不能直接当“证据存在概率”，它的排序目标也可能和当前 anchor eval 不一致。

### 修改约束

- 不用 cross-encoder score 单独作为 no-evidence threshold。
- 不删除 `none` 或 `lexical` rerank 模式。
- 没有 eval 报告之前，不声称 cross-encoder 是质量提升。
- reranker 内部不扩大召回候选，它只能排序已有 hits。

### 修改方案

保留 cross-encoder 为可配置 reranker。

新增几个 rerank 变体用于 ablation：

```text
none
lexical
cross_encoder_raw
cross_encoder_top10
cross_encoder_fused
```

其中 `cross_encoder_fused` 可以融合原始 retrieval score 和 cross-encoder score，例如：

```text
final_score = 0.6 * cross_encoder_score + 0.4 * original_retrieval_score
```

权重必须做成配置或实验参数，不能写死成“真理”。

### 为什么要这样改

raw cross-encoder 容易偏向语义上更完整、更像答案的 chunk。  
score fusion 可以保留一部分粗召回的 lexical / anchor 信号，避免 reranker 完全覆盖原始检索证据。

### 测试 / Eval

在两套数据上跑 rerank ablation：

- anchor retrieval eval
- natural question retrieval eval

指标：

- hit@1
- hit@k
- MRR
- top-hit answerability
- 每个 case 的 score distribution

验收标准：

- `cross_encoder_fused` 不能降低 anchor hit@k。
- 如果它降低 anchor hit@1 但提升 natural question answerability，要明确记录 tradeoff。
- 在选定目标指标没有超过 baseline 前，不把 fused rerank 设为默认。

禁止触碰：

- chunking
- domain router
- answer generator
- no-evidence threshold

## 模块 5：No-Evidence Refusal 检索不到拒答

### 当前问题

拒答必须基于“有没有可靠检索证据”。cross-encoder score 没有校准，不能单独决定是否有证据。

当前风险：

- 如果只看 cross-encoder score，某些不该回答的 query 也可能因为 reranker 分数高而绕过拒答。

### 修改约束

- 不用 cross-encoder score 单独决定拒答。
- 不为了提高回答率而放松拒答。
- 不取消 citation 要求。

### 修改方案

拒答继续基于 raw retrieval evidence：

- 原始 retrieval score
- retrieved hits 数量
- source / citation 是否可用
- domain-specific `min_retrieval_score`

reranker score 可以记录进 trace，但不能作为唯一 gate。

### 为什么要这样改

拒答是 grounding 边界，不是排序问题。它需要保守证据信号，而不是一个未校准的 rerank 分数。

### 测试 / Eval

继续保留并扩展 no-evidence 测试：

- gibberish query
- out-of-domain query
- domain-looking but unsupported query
- misleading keywords query

验收标准：

- unsupported query 必须拒答。
- refusal trace 必须说明检索证据不足的原因。
- 没有 citation 的答案不能通过。

禁止触碰：

- retrieval ranking logic
- reranker scoring logic
- chunk files

## 模块 6：Dense Vector Index 向量索引

### 当前问题

现在 dense retrieval 是内存版：

```text
加载所有 chunk
-> 计算 chunk embedding
-> 计算 query embedding
-> query 和所有 chunk 做 cosine similarity
-> 排序取 top-k
```

这对小 demo 可以，但不是生产式向量索引。

当前缺点：

- 没有持久化 vector index。
- 不能增量更新。
- 没有 index-level metadata filter。
- 没有 ANN 近似最近邻检索。
- corpus 变大后会慢、占内存。

### 修改约束

- 默认本地 demo 不依赖远程服务。
- 不在同一个改动里替换 hybrid retrieval。
- 加 vector index 时，不改 reranker。
- 当前 in-memory dense path 必须保留为 fallback。

### 修改方案

在现有 embedder/retriever 接口后面加一个可选本地 vector index backend。

第一阶段优先：

```text
FAISS local index
```

后续可选：

```text
Chroma
Qdrant
Milvus
pgvector
```

第一版只做本地 optional，不引入必须运行的外部服务。

### 为什么要这样改

vector index 主要是工程扩展性改造，不一定直接提升小数据集上的召回质量。它的价值是让系统更接近真实 RAG：

- embedding 可持久化
- index 可复用
- 查询更快
- 以后支持 metadata filter 和增量更新

### 测试 / Eval

比较：

- in-memory dense cosine
- FAISS dense index

指标：

- 小 corpus 上 top-k 是否一致或近似一致
- retrieval latency
- index build time
- index reload correctness

验收标准：

- 小 corpus 上 FAISS top-k 应该和 in-memory dense top-k 一致或高度接近。
- 如果 FAISS 不可用，hybrid retrieval 仍然能 fallback。

禁止触碰：

- BM25 implementation
- reranker
- answer generation
- LangGraph graph structure

## 模块 7：Query Rewrite / Expansion

### 当前问题

当前 query expansion 是规则型，通过 `query_expansion_mode` 控制。它不是完整的 LLM query rewrite 模块。

当前缺点：

- 可能漏掉同义改写。
- 可能加了对 routing 有帮助但对 retrieval 有害的词。
- 还没有和 retrieval / rerank 解耦评测。
- 还没有一个只评测 query rewrite 节点本身的独立 eval。
- 还没有把规则 rewrite 的输入输出、trace 和 eval 明确拆出来。

### 修改约束

- 不把 query rewrite 和 rerank 放在同一个改动里。
- 不改变用户原始意图。
- trace 里必须保留 original query。
- query rewrite 必须可关闭。
- 当前阶段不接任何 local-llm rewrite，避免引入额外模型变量。
- 如果未来要加 LLM rewrite，必须另开独立 spec 和 ablation，不能混入当前规则 rewrite 改造。

### 修改方案

把 query rewrite 拆成独立节点，位置放在 retrieval 之前：

```text
original_query
-> query_rewrite
-> rewritten_query
-> retrieve
```

query rewrite 节点输出必须写进 state 和 trace：

- `original_query`
- `rewritten_query`
- `expansion_rules`
- `rewrite_mode`
- `rewrite_backend`
- `rewrite_reason`
- `rewrite_changed`

新增配置：

```yaml
query_rewrite_backend: none | rules
```

规则 rewrite 输出建议使用结构化对象：

```json
{
  "rewritten_query": "...",
  "added_terms": ["..."],
  "removed_terms": ["..."],
  "reason": "...",
  "preserved_intent": true
}
```

如果 JSON 解析失败，必须 fallback 到原 query 或 rules rewrite，并在 trace 里记录失败原因。

### 为什么要这样改

query rewrite 会改变 retrieval target。它必须作为独立 node / 独立模块评测，不能藏在 retrieval 里面。

当前阶段先用规则 rewrite，是为了减少变量：先证明“哪些 query 需要改写、改写是否提升 retrieval”，再决定未来是否值得引入 LLM rewrite。

### 测试 / Eval

新增 query rewrite node-level eval：

- 是否保留原始意图
- 是否加入了期望 domain terms
- 是否加入了 forbidden terms
- rewrite 前后 retrieval hit@k 是否变化
- JSON 输出是否可解析
- rules 关闭时是否能回到原 query

新增数据集：

```text
data/eval/query_rewrite_v1.jsonl
```

每条 case 建议包含：

- `id`
- `domain`
- `query`
- `dialog_history`
- `expected_rewrite_contains_any`
- `expected_rewrite_contains_all`
- `forbidden_rewrite_terms`
- `expected_preserve_intent`
- `expected_retrieval_hit_not_worse`
- `notes`

新增 runner：

```text
src/eval/query_rewrite_eval_runner.py
```

runner 分两层评测：

1. 只跑 query rewrite 节点，检查改写文本。
2. 用 original query 和 rewritten query 分别跑 retrieval，对比 hit@k / MRR。

验收标准：

- rewrite 必须保留用户意图。
- rewrite 后 retrieval hit@k 必须持平或提升。
- 如果 rewrite 对某类 query 有害，必须能按类型关闭。
- `rules`、`none` 两种模式都能跑 eval。
- rewrite 报告必须列出改坏的 case，不能只看平均分。

禁止触碰：

- chunking
- rerank
- answer generation
- no-evidence threshold

## 模块 8：Answer Level Eval 回答质量评测

### 当前问题

当前 retrieval eval 主要看证据是否被召回，grounding verification 主要看答案是否被引用证据支持。  
但还缺一套面向最终 RAG 输出的 answer-level eval，用来回答：

```text
这个系统最终回答得好不好？
```

当前缺点：

- retrieval hit@k 高，不代表最终答案一定好。
- grounding supported，不代表答案完整覆盖用户意图。
- review loop pass，不代表拒答边界一定正确。
- 没有统一指标评估最终答案的 citation、groundedness、coverage、refusal correctness 和 unsupported claims。

### 修改约束

- 不为了 answer eval 改 answer generator。
- 不用 answer eval 反向修改 retrieval 标签。
- 不把 LLM judge 作为唯一真值。
- 第一版优先用 deterministic checks，LLM judge 只能作为可选辅助。
- eval case 必须保留期望行为和证据来源，不能只写“好/不好”。

### 修改方案

新增 answer-level eval 数据集：

```text
data/eval/rag_answer_level_v1.jsonl
```

每条 case 建议包含：

- `id`
- `domain`
- `query`
- `dialog_history`
- `expected_should_answer`
- `expected_should_refuse`
- `expected_domain`
- `expected_source_substrings`
- `required_citation_count`
- `required_answer_keywords_any`
- `required_answer_keywords_all`
- `forbidden_answer_keywords`
- `expected_answer_intent`
- `notes`

新增 runner：

```text
src/eval/rag_answer_level_eval_runner.py
```

runner 执行完整 RAG 链路，收集：

- router decision
- rewritten query
- top hits
- final answer
- citations
- grounding result
- review result
- trace

### 评测维度

第一版 answer-level eval 评测以下维度：

1. **citation_required**  
   最终答案是否包含来源引用。

2. **citation_support**  
   引用来源是否来自检索到的文档。

3. **groundedness**  
   答案中的主要事实是否能被引用文档支持。

4. **intent_coverage**  
   答案是否覆盖用户真正问的问题。

5. **refusal_correctness**  
   应该拒答时是否拒答；应该回答时是否没有过度拒答。

6. **unsupported_claims**  
   是否出现证据里没有的政策细节、数字、资格条件或建议。

7. **answer_completeness**  
   在证据允许范围内，答案是否给出足够完整的解释。

### 为什么要这样改

RAG 的最终目标不是只把 chunk 找出来，而是生成一个有证据、有边界、能回答用户问题的答案。  
answer-level eval 可以把 retrieval、rerank、grounding、review 的整体效果连接起来。

### 测试 / Eval

新增 smoke eval：

- 至少 10 条 answer-level case。
- 覆盖四类：
  - 正常可回答问题
  - 检索不到必须拒答
  - 跨 domain / ambiguous query
  - misleading keyword query

指标：

- `citation_pass_rate`
- `groundedness_pass_rate`
- `intent_coverage_rate`
- `refusal_correctness_rate`
- `unsupported_claim_rate`
- `overall_answer_pass_rate`

验收标准：

- 所有可回答 case 必须有 citation。
- 所有 unsupported case 必须拒答或澄清。
- `unsupported_claim_rate` 必须单独报告，不能被 overall average 掩盖。
- 每个失败 case 必须输出 final answer、citations、top hits 和 trace。

禁止触碰：

- retrieval implementation
- reranker implementation
- query rewrite implementation
- chunk files
- answer generator
  - 如果 eval 暴露答案问题，应另开 answer generation 改造模块，不能在 eval 模块里直接修。

## 推荐实施顺序

1. 先补结构化日志落盘，保证后续每个模块都有可复盘 trace。
2. 新增 natural question retrieval eval。
3. 新增 query rewrite node-level eval，并接入 `none | rules` 两种 rewrite backend。
4. 用 original query / rewritten query 对比 retrieval hit@k，确认 rewrite 有没有实际帮助。
5. 用 anchor eval 和 natural question eval 同时比较当前 retrieval/rerank variants。
6. 新增 answer-level eval，评估最终 RAG 回答质量。
7. 把 semantic v2 chunks 放到配置开关后面，和 v1 chunks 对比。
8. 等 eval 目标分清楚之后，再调 rerank。
9. 给 cross-encoder 增加 score distribution 报告。
10. retrieval 质量目标稳定后，再加 optional FAISS backend。

## 完成标准

一个模块只有满足以下条件，才算改完：

- 改动只发生在目标模块。
- 旧行为仍然可以配置回去。
- 有 before / after 报告。
- 报告包含 per-case failure。
- 最终结论必须明确说哪个指标提升、持平或下降。
- 不能通过修改无关模块让指标变好看。
