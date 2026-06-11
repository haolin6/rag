# Claim-level Grounding Repair Spec

日期：2026-06-07

## 1. 目标

本 spec 约束下一阶段的 claim-level grounding repair。目标不是只检查“答案里有没有 citation”，而是检查：

```text
每个关键 policy claim 是否能被它标注的 retrieved evidence 支撑。
```

当前项目已经有 answer-level eval 和 deterministic review loop，但它们仍主要覆盖 citation presence、citation 来源、关键词、拒答和明显 unsupported claim。下一阶段要把粒度下沉到 claim 级别：

```text
draft answer
-> extract policy claims
-> map each claim to cited evidence
-> verify claim-evidence support
-> revise unsupported claims from existing evidence
-> verify again
-> final answer / refusal
```

## 2. 范围边界

本阶段只设计 claim-level grounding，不改变以下模块的职责：

- 不改 domain router。
- 不改 tool router 的高层动作选择。
- 不把 retrieval repair loop 和 grounding repair loop 混成一个无限 agent loop。
- 不用离线 gold span 做线上判断；gold span 只用于 eval。
- 不把 citation presence 等同于 claim support。
- 不声称已完成独立人工专家评审。

和现有模块的关系：

| 模块 | 当前状态 | 本 spec 的关系 |
|---|---|---|
| `rag_answer_level_v1` | 已有 deterministic answer-level eval | 继续保留，作为 case-level 回归 |
| `multiagent_review` | 已有 deterministic reviewer loop | 后续可把 `citation_verifier` 升级为 claim-level verifier |
| `grounding_verify` trace | 已有 supported / unsupported 级别 trace | 后续细化为 per-claim trace |
| retrieval / rerank | 已完成多组 ablation | claim verifier 只使用已检索证据，不在 verify 阶段偷偷补检索 |

## 3. 实施顺序与依赖关系

本项目应先落地 bounded retrieval repair loop，再把 claim-level grounding 从 `audit_only` 推到 `repair / strict`。原因是：

```text
retrieval repair 解决“有没有找对证据”
claim-level grounding 解决“答案有没有忠实使用证据”
```

如果先做 claim repair，而 retrieval 仍然只做单次检索，系统会经常进入下面的失败链：

```text
当前 query 表达省略 / 指代 / 术语不匹配
-> retrieval 找错或找少
-> answer 缺少可支撑 evidence
-> claim verifier 判 unsupported
-> repair 只能删 claim 或拒答
-> over_refusal_rate 上升
```

所以 claim verifier 不能替代 retrieval repair。它只能作为下游安全闸，不能补上游证据供给。

### 第一版实现策略：shared helper 同步接入 classic 与 LangGraph

第一版不把 retrieval repair / claim grounding 只写成 LangGraph 节点。当前默认 runtime 仍是 classic path，`chat`、`eval-agent`、`eval-review` 都支持 `--orchestration classic|langgraph`，因此第一版必须把核心逻辑落成可复用 helper，再由 classic `DomainAgent.handle` 和 LangGraph `AgentState` path 同步调用。

推荐落点：

- shared helper：放在 runtime 层，负责 `raw_query_attempt -> sufficiency -> history/contextualize -> rewrite_attempt` 的有界流程。
- classic path：在原先直接调用 `rewrite_query_for_domain` 和 `retrieve_hits` 的位置改为调用 shared helper。
- LangGraph path：节点可以保留，但节点内部也调用同一个 shared helper，不另写一套判断逻辑。
- eval runner：必须能显式跑 `--orchestration classic` 和 `--orchestration langgraph`，并比较 trace schema 是否一致。

验收口径：

1. 若第一版使用 shared helper，则验收命令必须同时覆盖 classic 和 LangGraph。
2. 若第一版没有同步接入 classic，则所有验收命令必须显式写 `--orchestration langgraph`，且 spec 不得声称默认 runtime 已具备该能力。
3. 推荐采用 shared helper；否则会出现文档 claim 覆盖默认 runtime、但实际默认路径未生效的 P1 风险。

推荐落地顺序：

| 阶段 | 要做什么 | 为什么先后这样排 | 是否改 final answer |
|---|---|---|---:|
| A | `raw_query_retrieval_attempt` | 第一次检索必须使用 `request.query` 原文，不允许先调用 `rewrite_query_for_domain`；先建立 raw query baseline 和 attempt trace | 否 |
| B | `query_sufficiency_check` | 先判断当前 query 是否自足，避免低分就无脑读 history | 否 |
| C | `history_resolution_check` + `contextualize_query` | 只在缺对象/条件时补 history，修复多轮省略问题 | 否 |
| D | `repair_query_rewrite` + 第三次检索 | 仅当 raw query / contextualized query 检索仍 weak，且 query 已自足但词面不匹配时，才调用现有 `query_rewrite_backend`；该 rewrite 属于 repair loop 的 D 阶段，不再是首次检索前置步骤 | 否 |
| E | retrieval repair eval | 先证明正确证据更容易进上下文 | 否 |
| F | claim-level verifier `audit_only` | 只记录 claim support，不影响答案，用来校准 verifier | 否 |
| G | claim-level `repair` / `strict` | 在证据供给稳定后，再启用修复或高风险拒答 | 是 |

第一版代码实现时，`claim_level_enabled=false` 仍应是默认值。Claim verifier 可以先在 eval runner 或 runtime `audit_only` 模式里跑，产出 `claim_support_rate`、`citation_entailment_rate`、`unsupported_claim_rate`，但不改变用户答案。只有当 retrieval repair 的 trace 和 eval 稳定后，才启用 `repair` 或 `strict`。

### 3.1 当前数据条件下的顺序

当前可用测试数据决定了不能一步跳到复杂 online verifier：

| 数据 / 报告 | 当前可测什么 | 不适合直接测什么 |
|---|---|---|
| `data/eval/doc2dial_gold_retrieval_validation_v1.jsonl` | 单轮 gold-span retrieval，1183 条主 eval，可测 `span_hit@k / MRR` | 不能代表 `irs / medicare`，也不测答案生成 |
| `data/eval/doc2dial_gold_retrieval_validation_context_v1.jsonl` | 57 条上下文依赖 case，可测 history contextualization 是否改善 retrieval | 数量小，只适合作为第一版 loop smoke / dev |
| `data/eval/rag_answer_level_v1.jsonl` | 当前四域 answer-level checklist、citation、拒答和 forbidden keyword 回归 | 不是 claim-level entailment gold set |
| `data/eval/agent_dialogue_eval_v1.jsonl` | routed-agent 端到端教学级回归 | 不足以证明 claim-level support |
| `data/eval/multiagent_review_v1.jsonl` | deterministic review override 行为 | 不足以证明 per-claim verifier |
| `reports/manual_quality_review_pack_v1.csv` | assisted source-check 复核材料 | 不是独立专家评审，也不是自动 verifier 训练集 |

因此，第一版 claim-level eval 需要新建小而准的 curated 数据集：

```text
data/eval/claim_grounding_v1.jsonl
```

但在它影响 runtime 前，必须先用现有 `doc2dial_gold` 的 main/context eval 验证 retrieval repair。

### 3.2 现有架构下的落点

当前 runtime 已有：

- `RoutedAgentEngine`
- `run_with_review_graph`
- `DomainRegistry`
- `DomainRetriever`
- `query_rewrite_backend=rules`
- `rerank_backend`
- `debug_trace`
- `grounding_verify`

第一版不要新建一套独立 agent 框架。必须先修正现有 `query_rewrite_backend=rules` 的语义边界：它不再表示“所有检索前先 rewrite”，而表示“retrieval repair D 阶段允许使用的 rewrite backend”。首次 retrieval 永远使用 raw `request.query`。

| 新节点 / helper | 推荐落点 | classic path 要求 | LangGraph path 要求 |
|---|---|---|---|
| `raw_query_retrieval_attempt` | shared runtime helper | 在 `DomainAgent.handle` 中先用 `request.query` retrieve | 在 retrieval 节点中先用 `state["request"].query` retrieve |
| `query_sufficiency_check` | shared runtime helper | 不读 history，只读 raw query 和 raw hits | 同 classic |
| `history_resolution_check` | shared runtime helper | 只在 query 缺对象/条件时读取 `dialog_history` | 同 classic |
| `contextualize_query` | shared runtime helper | 只补槽位，不新增政策事实 | 同 classic |
| `repair_query_rewrite` | shared runtime helper，复用现有 `query_rewrite_backend` | 仅 D 阶段调用 | 仅 D 阶段调用 |
| `claim_grounding_verify` | claim grounding helper / eval runner | audit-only 先接 classic review path | graph 节点只包装同一个 helper |

兼容策略：保留 CLI / YAML 中已有 `query_rewrite_backend` 字段，但文档和实现都要把它解释为 repair-loop rewrite backend。若 `retrieval_repair.enabled=false`，可以保持旧行为用于回归对比；若 `retrieval_repair.enabled=true`，首次检索不得被 rewrite。

## 4. 三层防线

### 4.1 第一层：生成阶段约束

生成器必须被约束为 evidence-grounded answer generator，而不是自由问答模型。

硬约束：

1. 每个关键 policy claim 必须带 citation marker。
2. citation marker 必须引用当前请求的 retrieved context 或 tool observation。
3. 没有 retrieved evidence 支撑的政策事实不能写成肯定句。
4. 如果 evidence 不足，回答必须转为澄清、拒答或低置信度说明。
5. 不能用 citation 装饰整段答案；citation 应靠近被支撑的 claim。
6. 工具结果和政策检索结果要分开标注 provenance，不能混用。

关键 policy claim 定义：

| 类型 | 例子 | 是否需要 citation |
|---|---|---|
| 资格条件 | “SSI 通常要求收入和资源符合限制。” | 是 |
| 金额 / 百分比 / 期限 | “Part B 每晚 12 个月可能增加 10% penalty。” | 是 |
| 申请步骤 | “可以在线申请 IRS installment agreement。” | 是 |
| 例外条件 | “Special Enrollment Period 可能避免 late enrollment penalty。” | 是 |
| 一般礼貌语 | “我可以帮你看这个问题。” | 否 |
| 澄清问题 | “你问的是 Part B 还是 Part D？” | 否，但必须有缺失槽位原因 |

推荐输出结构：

```json
{
  "answer": "最终给用户看的回答。",
  "claims": [
    {
      "claim_id": "c1",
      "text": "Part B late enrollment penalty 通常会加到 monthly premium 上。",
      "citation_markers": ["[1]"],
      "mapped_evidence_ids": ["medicare_002"],
      "risk_level": "high"
    }
  ],
  "citation_style": "inline_numeric_marker_mapped_to_citation_index"
}
```

如果当前 response mode 仍是 template，不强制先输出 JSON；但内部 trace 必须能恢复出 `claim_id -> claim_text -> citation_markers -> mapped_evidence_ids`。

### 4.2 第二层：自动 verifier

Verifier 负责判断 claim 与 evidence 的支持关系。它不是再生成答案，也不应该新增事实。

输入：

```json
{
  "query": "",
  "domain": "medicare",
  "claim": {
    "claim_id": "c1",
    "text": "",
    "citations": ["medicare_002"],
    "risk_level": "high"
  },
  "evidence": [
    {
      "chunk_id": "medicare_002",
      "title": "",
      "source": "",
      "snippet": ""
    }
  ]
}
```

输出：

```json
{
  "claim_id": "c1",
  "support_status": "supported",
  "confidence": 0.91,
  "supporting_evidence_ids": ["medicare_002"],
  "reason": "Evidence states the same penalty condition and billing consequence.",
  "verifier_backend": "rules"
}
```

`support_status` 取值：

| 状态 | 含义 | 后续动作 |
|---|---|---|
| `supported` | evidence 明确支持 claim | 保留 |
| `partially_supported` | evidence 支持部分内容，但 claim 有额外细节 | 修窄 claim 或拆分 |
| `unsupported` | citation 存在，但 evidence 不支持 claim | 删除或基于 evidence 重写 |
| `contradicted` | evidence 与 claim 相反 | 必须修正；修正失败则拒答 |
| `not_verifiable` | evidence 不足以判断 | 降级或拒答 |
| `not_a_policy_claim` | 不是政策事实 claim | 不进入 support rate 统计 |

Verifier backend 分级：

| backend | 用途 | 优点 | 限制 |
|---|---|---|---|
| `rules` | 第一版 deterministic smoke | 稳定、低延迟、可测试 | 只能覆盖数字、实体、否定、citation 近邻等显式错误 |
| `nli` | 小型 entailment 模型 | 比规则更泛化，成本低于 LLM | 需要模型选择和校准 |
| `llm_judge` | 高风险或离线 audit | 对复杂 paraphrase 更强 | 成本、延迟、judge drift，需要抽样复核 |

第一版建议顺序：

1. 先实现 `rules` backend 和数据 schema。
2. 离线用 `llm_judge` 或人工抽样复核校准规则误判。
3. 有稳定 failure slice 后，再决定是否接 NLI 或 stronger verifier model。

### 4.3 第三层：eval / audit

离线 eval 负责衡量系统是否真的降低 unsupported claims，而不是只让答案更保守。

新增数据集建议：

```text
data/eval/claim_grounding_v1.jsonl
```

case schema：

```json
{
  "id": "claim_grounding_v1_001",
  "eval_type": "claim_level_grounding",
  "domain": "medicare",
  "query": "",
  "retrieved_context": [
    {
      "chunk_id": "medicare_002",
      "title": "",
      "source": "",
      "snippet": ""
    }
  ],
  "draft_answer": "",
  "expected_claims": [
    {
      "claim_id": "c1",
      "text": "",
      "expected_support_status": "supported",
      "expected_evidence_ids": ["medicare_002"],
      "risk_level": "high"
    }
  ],
  "forbidden_claims": [
    "Part B late enrollment penalty is a one-time fee"
  ],
  "source_basis": "chunk:medicare_002",
  "label_method": "assistant_source_grounded_then_manual_check",
  "split": "dev",
  "case_category": "supported_claim"
}
```

必须覆盖的 case 类型：

| 类型 | 目的 |
|---|---|
| `supported_claim` | 正确 claim + 正确 citation 应通过 |
| `citation_present_but_wrong_evidence` | citation 存在但不支持 claim，应失败 |
| `partially_supported_claim` | evidence 只支持部分内容，应修窄 |
| `contradicted_claim` | evidence 与 claim 相反，应强制修正 |
| `numeric_overclaim` | 金额、比例、期限不一致，应失败 |
| `condition_missing` | 漏掉前提条件导致 claim 过宽，应修窄 |
| `no_evidence_policy_claim` | 没有 citation 的政策 claim，应拒答或删除 |
| `non_policy_sentence` | 礼貌语或流程语不应误报 |

核心指标：

| 指标 | 定义 | 方向 |
|---|---|---|
| `claim_support_rate` | policy claims 中 `supported` 比例 | 越高越好 |
| `unsupported_claim_rate` | policy claims 中 `unsupported / contradicted / not_verifiable` 比例 | 越低越好 |
| `citation_presence_rate` | 关键 policy claims 是否带 citation | 越高越好 |
| `citation_entailment_rate` | 带 citation 的 claim 是否被 citation 支撑 | 越高越好 |
| `repair_success_rate` | 修复后 unsupported claim 是否变为 supported 或安全拒答 | 越高越好 |
| `over_refusal_rate` | 明明 evidence 足够却拒答的比例 | 越低越好 |
| `verifier_false_positive_rate` | supported claim 被误判为 unsupported | 越低越好 |
| `verifier_false_negative_rate` | unsupported claim 被误判为 supported | 越低越好 |
| `avg_verifier_latency_ms` | verifier 平均延迟 | 越低越好 |

上线或默认启用前，至少要报告：

```text
claim_support_rate
unsupported_claim_rate
citation_entailment_rate
repair_success_rate
over_refusal_rate
avg_verifier_latency_ms
```

## 5. Grounding Repair 流程

推荐流程：

```text
answer_generation
-> claim_extraction
-> claim_evidence_mapping
-> claim_support_verify
-> if all supported: final
-> if partially_supported: revise_claims_from_evidence
-> if unsupported/contradicted: remove_or_rewrite_from_evidence
-> claim_support_verify again
-> if still unsupported: no_evidence_refusal or clarification
```

### Citation marker 到 evidence 的第一版映射规则

当前答案文本使用 `[1]`、`[2]` 形式的 citation marker，而 `AgentResponse.citations` 和 retrieved hits 使用 `chunk_id`。第一版不要求生成器直接输出 `chunk_id` marker，先采用稳定位置映射：

```text
[n] -> citations[n-1].chunk_id
```

如果 `citations` 缺失但 trace 中有当前请求的 `hits`，允许降级为：

```text
[n] -> hits[n-1].chunk_id
```

映射必须写入 trace：

```json
{
  "stage": "claim_evidence_mapping",
  "mapping_method": "inline_numeric_to_citations_index",
  "marker": "[1]",
  "citation_index": 0,
  "chunk_id": "medicare_002",
  "mapping_status": "mapped"
}
```

失败时必须记录原因，不得静默跳过：

- `marker_out_of_range`：`[n]` 超出 citations / hits 长度。
- `missing_citations_and_hits`：没有可映射 evidence。
- `duplicate_or_ambiguous_marker`：同一 claim 附近 marker 无法唯一绑定。
- `no_inline_marker_for_policy_claim`：policy claim 缺 citation marker。

这些失败进入 `not_verifiable` 或 `unsupported`，并计入 claim-level details。

约束：

1. 最多修复 1 次；高风险模式最多 2 次。
2. 修复只能使用已检索 evidence 和 tool observation。
3. 修复阶段不能新增未检索事实。
4. 如果 claim 需要新证据，必须回到 retrieval repair loop，而不是 verifier 自己检索。
5. `contradicted` 优先级高于 `unsupported`；出现 contradicted 时不能直接放行。
6. `partially_supported` 不一定拒答，优先修窄 claim。
7. 所有 per-claim verdict 必须写入 trace。

Trace schema：

```json
{
  "stage": "claim_grounding_verify",
  "verifier_backend": "rules",
  "claims": [
    {
      "claim_id": "c1",
      "text": "",
      "citations": ["medicare_002"],
      "support_status": "supported",
      "confidence": 0.91,
      "reason": ""
    }
  ],
  "unsupported_claim_count": 0,
  "next_action": "final"
}
```

修复 trace：

```json
{
  "stage": "claim_grounding_repair",
  "repair_backend": "template",
  "input_unsupported_claims": ["c2"],
  "action": "revise_from_evidence",
  "changed_claims": [
    {
      "claim_id": "c2",
      "before": "You will never pay a penalty.",
      "after": "If no exception applies, Part B late enrollment can lead to a penalty."
    }
  ],
  "repair_attempt": 1
}
```

## 6. Runtime 配置

### 6.1 Runtime surface：AgentState / RuntimeConfig / CLI / YAML

新增字段必须默认关闭，并保持旧命令不变。

AgentState 建议新增：

| 字段 | 含义 |
|---|---|
| `original_query` | 原始 `request.query`，不可被 rewrite 覆盖 |
| `retrieval_attempts` | 每次 retrieval 的 attempt trace |
| `query_sufficiency` | raw query 是否自足 |
| `history_resolution` | history 是否能补齐缺失槽位 |
| `contextualized_query` | history 补齐后的 query |
| `rewritten_query` | D 阶段 rewrite 后 query |
| `retrieval_repair_status` | `sufficient / repaired / no_evidence / needs_clarification` |
| `claim_grounding_result` | per-claim audit verdict |
| `claim_repair_result` | repair 前后变更 |
| `claim_grounding_mode` | `off / audit_only / repair / strict` |

RuntimeConfig / YAML 建议新增：

```yaml
retrieval_repair:
  enabled: false
  max_retrieval_attempts: 3
  query_sufficiency_backend: rules
  history_resolution_backend: rules
  contextualize_backend: rules
  rewrite_backend: rules
  evidence_check_backend: rules
  write_attempt_trace: true

grounding:
  claim_level_enabled: false
  mode: off  # off | audit_only | repair | strict
  claim_extraction_backend: rules
  claim_verifier_backend: rules
  claim_repair_backend: template
  max_repair_attempts: 1
  high_risk_domains:
    - medicare
    - irs
  high_risk_force_verifier: true
```

CLI 建议新增：

```text
--retrieval-repair
--no-retrieval-repair
--claim-grounding-mode off|audit_only|repair|strict
--claim-verifier-backend rules|nli|llm_judge
--claim-repair-backend template|none
```

兼容策略：

1. 默认值必须等价于当前行为。
2. 旧命令不加新参数时，不得改变 final answer。
3. `repair/strict` 必须显式开启；不得因为 config loader 读不到字段就隐式开启。
4. eval runner 输出必须包含实际解析后的 runtime config，避免 YAML、CLI 和默认值不一致。
5. 所有新增节点必须写入 `debug_trace`，并能被 run log 聚合。

### 6.2 运行模式

| 模式 | 配置 | 适用场景 |
|---|---|---|
| `off` | `claim_level_enabled=false` | 当前默认，保持回归稳定 |
| `audit_only` | verify but do not modify answer | 离线评估、灰度观察 |
| `repair` | verify + revise once | 高风险政策回答 |
| `strict` | verify + repair + refuse on unresolved claim | 医疗、金融、法律、政策高风险场景 |

配置约束：

1. `retrieval_repair.enabled=false` 和 `grounding.claim_level_enabled=false` 应保持默认，直到 eval 证明不回归。
2. `grounding.mode=repair/strict` 依赖 `retrieval_repair.enabled=true` 或等价证据供给稳定性证明。
3. `claim_grounding_verify` 不能触发新的 retrieval；需要新证据时返回 `needs_retrieval_repair`。
4. `strict` 只应对高风险 domain 或高风险 claim 启用，不应直接覆盖所有普通请求。
5. 第一版不要直接全局默认启用 `strict`。先在 `audit_only` 跑 eval，再对 `medicare / irs` 的高风险 case 局部开启 `repair`。

### 6.3 与现有 `grounding_verify` / `MultiAgentReviewLoop` 的顺序

当前 `grounding_verify` 是 answer-level coarse gate：检查 citation 是否存在、inline marker 是否存在、答案和 retrieved evidence 是否有弱重合。它不是 per-claim entailment verifier。

第一版顺序固定为：

```text
retrieval repair
-> answer generation
-> coarse grounding_verify
-> claim_grounding audit/repair
-> MultiAgentReviewLoop citation_verifier / risk_reviewer
-> coordinator final
```

规则：

1. `grounding_verify` 先运行，用于快速拦截缺 citation、缺 marker、低 evidence overlap。
2. `audit_only` 即使在 coarse `grounding_verify` fail 后也要运行，只写 trace 和 metrics，不改 final answer；这样才能收集 coarse fail 与 per-claim fail 的对应关系。
3. `repair` / `strict` 模式下，如果 coarse fail 是 `missing_citations` 或 `missing_evidence_text`，claim repair 不得编造 evidence，只能走 clarification / no-evidence refusal。
4. `claim_grounding_verify` 负责 claim -> evidence support；`_citation_verifier` 继续负责 deterministic review-loop 的保守 override，不在第一版承担 per-claim entailment。
5. 若 claim repair 已经改写 final answer，`_citation_verifier` 只能审核改写后的 final answer，不应重新执行 retrieval。

## 7. 每步验收文档要求

每个阶段完成后，必须写一份验收文档。代码、数据、eval runner 或配置改完但没有验收文档，不能算该阶段完成。

验收文档的目标是把闭环写清楚：

```text
本步要解决什么问题
-> 实际改了什么
-> 用什么数据和命令测试
-> 指标/日志结果是什么
-> 结果说明什么
-> 有没有回归或边界
-> 是否允许进入下一步
```

推荐目录：

```text
reports/experiments/retrieval_repair/
reports/experiments/claim_grounding/
```

推荐文件命名：

```text
reports/experiments/retrieval_repair/step_a_retrieval_trace_acceptance.md
reports/experiments/retrieval_repair/step_b_query_sufficiency_acceptance.md
reports/experiments/retrieval_repair/step_c_history_contextualization_acceptance.md
reports/experiments/retrieval_repair/step_d_query_rewrite_acceptance.md
reports/experiments/retrieval_repair/step_e_retrieval_repair_eval_acceptance.md
reports/experiments/claim_grounding/step_f_claim_audit_acceptance.md
reports/experiments/claim_grounding/step_g_claim_repair_strict_acceptance.md
```

### 7.1 必填结构

每份验收文档必须包含以下段落：

```markdown
# <阶段名> 验收报告

日期：
阶段：
状态：passed / partial / failed

## 1. 本步目标

说明本步解决什么问题，为什么要做。

## 2. 实际改动

- 代码文件：
- 数据文件：
- 配置文件：
- 报告文件：

## 3. 测试数据与命令

列出使用的数据集、case 数、运行命令和输出路径。

## 4. 指标结果

用表格列出核心指标、baseline、当前结果、变化。

## 5. 效果解释

解释指标说明了什么，是否解决了本步目标。

## 6. 失败样本与边界

列出失败类型、典型 case、不能 claim 的内容。

## 7. 回归检查

说明 `eval-review`、`rag_answer_level_v1`、agent dialogue eval、gold retrieval eval 是否回归。

## 8. 结论与下一步

明确写：
- 是否通过本阶段验收
- 是否允许进入下一阶段
- 下一阶段入口是什么
```

### 7.2 各阶段验收重点

| 阶段 | 验收文档必须回答的问题 | 必须附带的指标 / 证据 |
|---|---|---|
| A. retrieval attempt trace | 每次 retrieval 是否可复盘？ | `trace_complete_rate`、样例 trace、run log 路径 |
| B. query_sufficiency_check | 是否只判断当前 query，不偷看 history？ | node-level case 表、`unnecessary_history_rate` |
| C. history contextualization | 是否只在缺槽位时补 history？ | context eval 指标、`wrong_history_injection_rate`、失败样本 |
| D. query rewrite | rewrite 是否只处理术语不匹配？ | rewrite 前后 query、retrieval 指标、rewrite 误改率 |
| E. retrieval repair eval | loop 是否让正确证据更容易进入上下文？ | `span_hit@1/5/20`、`span_mrr`、attempt count、baseline 对比 |
| F. claim audit-only | verifier 是否能发现 unsupported claim 且不改答案？ | `claim_support_rate`、`citation_entailment_rate`、`unsupported_claim_rate`、per-claim details |
| G. claim repair / strict | repair 是否只基于已检索证据修正？ | `repair_success_rate`、`over_refusal_rate`、strict refusal cases、回归结果 |

### 7.3 进入下一步的门槛

阶段推进必须满足：

1. A/B/C/D 任一步没有 trace 或 node-level details，不能进入 E。
2. E 没有独立 retrieval repair eval 报告，不能让 claim verifier 改 final answer。
3. F 没有 `audit_only` 报告，不能启用 `repair`。
4. G 没有 `over_refusal_rate`，不能只凭 unsupported claim 降低就 claim 成功。
5. 任一阶段如果现有 `eval-review` 或 `rag_answer_level_v1` 回归，必须先修回归再进入下一步。

### 7.4 验收文档的 claim 边界

验收文档必须把“完成了什么”和“不能 claim 什么”分开写。

示例：

```text
可以 claim：
- query_sufficiency_check 已能在 curated node-level case 上区分 standalone query 和 history-dependent query。
- retrieval attempts 已写入 trace。

不能 claim：
- 已完成生产级多轮检索修复。
- history contextualization 已提升所有 domain 的真实用户效果。
- claim-level verifier 已经能替代人工审核。
```

## 8. 测试要求

### 8.1 Retrieval repair unit tests

建议新增：

```text
tests/test_retrieval_repair_loop.py
```

必须覆盖：

1. `retrieve_current_query` 永远先于 history 和 rewrite 执行。
2. `query_sufficiency_check` 只读取当前 query，不读取 history。
3. 当前 query 有明确 `policy_object` 和 `question_facet` 时，不触发 history resolution。
4. 当前 query 缺对象但有 facet 时，才触发 `history_resolution_check`。
5. `history_resolution_check` 只能从已有 `dialog_history` 补对象/条件，不能新增政策事实。
6. `contextualize_query` 只补槽位，不改变用户原始问题意图。
7. query 自足但 retrieval weak 时，才进入 rewrite。
8. rewrite 只处理术语不匹配，不负责补 history。
9. 最多 3 次 retrieval attempt，超过上限必须 clarify 或 no-evidence refusal。
10. 每次 attempt 都写入 `attempt_id`、`attempt_type`、`query`、`reason`、`top_hits`、`evidence_status`、`next_action`。
11. runtime evidence check 不允许读取 gold span 字段。
12. retrieval repair 只对 `used_tool == "retrieve_knowledge"` 生效；`no_tool`、`ask_clarification`、`handoff_human_support`、`query_application_status`、`query_loan_servicer_status` 等现有 bypass / external tool 分支不得硬塞进 retrieval repair loop。

### 8.2 Retrieval repair eval tests

当前数据条件下，第一版 retrieval repair eval 分两套：

| Eval | 输入 | 目标 | 指标 |
|---|---|---|---|
| single-turn gold eval | `data/eval/doc2dial_gold_retrieval_validation_v1.jsonl` | 确认 loop 不伤害自足 query | `span_hit@1/5/20`、`span_mrr`、attempt count、unnecessary history rate |
| context gold eval | `data/eval/doc2dial_gold_retrieval_validation_context_v1.jsonl` | 验证 history contextualization 能补省略/指代 | `span_hit@1/5/20`、`span_mrr`、history_resolution_accuracy、wrong_history_injection_rate |

建议新增 runner：

```text
src/eval/retrieval_repair_loop_eval_runner.py
```

建议命令必须显式加载 Doc2Dial gold domain config，不能使用默认 `configs/domains`。原因是默认 runtime domain 只有 `irs / medicare / ssa / studentaid`，而 Doc2Dial gold eval 覆盖 `dmv / ssa / studentaid / va`；如果不显式传入 `configs\domains_doc2dial_gold`，`dmv / va` 会被错误排除，或误走当前产品 domain 配置。

主 eval frozen baseline：

```powershell
.venv_full_ml_cleanroom\Scripts\python.exe -m src.eval.retrieval_repair_loop_eval_runner --cases data\eval\doc2dial_gold_retrieval_validation_v1.jsonl --domain-config-dir configs\domains_doc2dial_gold --chunk-variant section_medium --embedding-backend tfidf --rerank-backend none --mode current_query_only --metrics-out reports\experiments\retrieval_repair_single_turn_baseline_report.csv --details-out reports\experiments\retrieval_repair_single_turn_baseline_details.jsonl
```

主 eval repair loop eval：

```powershell
.venv_full_ml_cleanroom\Scripts\python.exe -m src.eval.retrieval_repair_loop_eval_runner --cases data\eval\doc2dial_gold_retrieval_validation_v1.jsonl --domain-config-dir configs\domains_doc2dial_gold --chunk-variant section_medium --embedding-backend tfidf --rerank-backend none --mode repair_loop --baseline-metrics reports\experiments\retrieval_repair_single_turn_baseline_report.csv --baseline-details reports\experiments\retrieval_repair_single_turn_baseline_details.jsonl --metrics-out reports\experiments\retrieval_repair_single_turn_repair_report.csv --details-out reports\experiments\retrieval_repair_single_turn_repair_details.jsonl
```

context eval frozen baseline：

```powershell
.venv_full_ml_cleanroom\Scripts\python.exe -m src.eval.retrieval_repair_loop_eval_runner --cases data\eval\doc2dial_gold_retrieval_validation_context_v1.jsonl --domain-config-dir configs\domains_doc2dial_gold --chunk-variant section_medium --embedding-backend tfidf --rerank-backend none --mode current_query_only --metrics-out reports\experiments\retrieval_repair_context_baseline_report.csv --details-out reports\experiments\retrieval_repair_context_baseline_details.jsonl
```

context repair loop eval：

```powershell
.venv_full_ml_cleanroom\Scripts\python.exe -m src.eval.retrieval_repair_loop_eval_runner --cases data\eval\doc2dial_gold_retrieval_validation_context_v1.jsonl --domain-config-dir configs\domains_doc2dial_gold --chunk-variant section_medium --embedding-backend tfidf --rerank-backend none --mode repair_loop --baseline-metrics reports\experiments\retrieval_repair_context_baseline_report.csv --baseline-details reports\experiments\retrieval_repair_context_baseline_details.jsonl --metrics-out reports\experiments\retrieval_repair_context_report.csv --details-out reports\experiments\retrieval_repair_context_details.jsonl
```

Runner 输出必须在 metrics CSV / JSON summary 中写明实际运行配置，至少包括：

| 字段 | 要求 |
|---|---|
| `actual_domain_config_dir` | 必须记录解析后的 `configs\domains_doc2dial_gold` 绝对或 repo 相对路径 |
| `domains_loaded` | 必须列出实际加载的 domain，例如 `dmv / ssa / studentaid / va` |
| `chunk_variant` | 必须记录 `span_atomic / section_small / section_medium` 等实际 chunk variant |
| `embedding_backend` 或 `retrieval_backend` | 必须记录实际 retrieval backend，例如 `tfidf` |
| `rerank_backend` | 必须记录 `none / lexical / cross-encoder` 等实际 rerank backend |
| `case_count_by_domain` | 必须按 domain 写出分母，避免 gold eval 被部分 domain 静默跳过 |

#### Chunk variant 硬约束

`--chunk-variant` 不能只是写入 metadata，必须实际控制每个 Doc2Dial gold domain 的知识源路径解析。

当命令传入：

```text
--domain-config-dir configs\domains_doc2dial_gold --chunk-variant section_medium
```

runner 必须把每个 domain 的 `knowledge_source_paths` 解析或改写到：

```text
data/knowledge/doc2dial_gold/<domain>/chunks_section_medium_v1.jsonl
```

同理，`section_small` 必须解析到：

```text
data/knowledge/doc2dial_gold/<domain>/chunks_section_small_v1.jsonl
```

metrics / details 必须输出：

```json
{
  "requested_chunk_variant": "section_medium",
  "actual_knowledge_source_paths_by_domain": {
    "dmv": "data/knowledge/doc2dial_gold/dmv/chunks_section_medium_v1.jsonl",
    "ssa": "data/knowledge/doc2dial_gold/ssa/chunks_section_medium_v1.jsonl",
    "studentaid": "data/knowledge/doc2dial_gold/studentaid/chunks_section_medium_v1.jsonl",
    "va": "data/knowledge/doc2dial_gold/va/chunks_section_medium_v1.jsonl"
  }
}
```

硬性失败条件：

1. 任一 domain 的实际加载路径不包含 requested `chunk_variant`，必须 fail fast。
2. 任一 requested chunk file 不存在，必须 fail fast。
3. 不允许只读取 `configs/domains_doc2dial_gold/*.yaml` 中已有的 `knowledge_source_paths` 后把 `chunk_variant` 写进 metadata；这会导致命令声称跑 `section_medium`，实际仍加载 `chunks_section_small_v1.jsonl`。
4. details 中每条 prediction 必须记录 `domain`、`requested_chunk_variant`、`actual_knowledge_source_path`，方便定位单个 domain 的加载错误。

如果 runner 发现 case 中存在未加载 domain，必须 fail fast；不得把缺失 domain 当作普通 retrieval miss。

最低验收：

1. `current_query_only` 必须先用同一个 runner、同一组配置分别生成 frozen baseline：
   - 主 eval baseline：`data\eval\doc2dial_gold_retrieval_validation_v1.jsonl`
   - context eval baseline：`data\eval\doc2dial_gold_retrieval_validation_context_v1.jsonl`
2. 每个 `repair_loop` 报告必须引用对应同一 `--cases` 文件的 frozen baseline。主 eval repair loop 只能引用主 eval baseline；context repair loop 只能引用 context baseline。
3. 主 eval repair loop vs 主 eval current_query_only baseline：
   - `span_hit@20` 不得下降。
   - `delta_span_mrr = current_span_mrr - baseline_span_mrr` 必须 `>= -0.01`。
   - 如果 `delta_span_mrr < -0.01`，必须列出 failure slice，并将该阶段验收标记为 `partial` 或 `failed`，不得写成通过。
   - `unnecessary_history_rate = 0` on clearly standalone / self-contained cases。
   - 必须按 `query_sufficiency=standalone` 子集单独报告分母与触发次数，例如 `unnecessary_history_triggered=0/312`。
   - 如果 repair loop 对自足 query 触发了 rewrite 或 history contextualization，details 必须记录 `case_id`、触发节点、触发原因、baseline rank、current rank 和是否伤害 gold span。
4. context eval repair loop vs context eval current_query_only baseline：
   - `span_hit@20` 或 `span_mrr` 应有提升；如果没有提升，必须产出可解释 failure slice。
   - 必须报告 `history_resolution_accuracy`、`wrong_history_injection_rate`、attempt count 分布。
   - 不允许用主 eval 1183 条 baseline 与 context eval 57 条 current 直接比较。
5. 两组 baseline/current 都必须满足同源硬约束：
   - `baseline_metrics_path` / `baseline_details_path` 来自同一个 `--cases` 文件。
   - baseline 与 current 的 case id 集合完全一致；如顺序不同，必须按 id join 后比较。
   - baseline 与 current 的 `case_count_by_domain` 完全一致。
   - baseline 与 current 的 `domain_config_dir`、`chunk_variant`、`embedding_backend`、`rerank_backend` 完全一致。
   - metrics summary 必须写出 `baseline_cases_path`、`current_cases_path`、`baseline_case_count_by_domain`、`current_case_count_by_domain`、`case_id_set_match`。
6. `trace_complete_rate = 1.0`。
7. `wrong_history_injection_rate = 0` on curated smoke cases。
8. 如果当前还没有同 runner frozen baseline，可以临时引用已有 Doc2Dial gold 报告中 `section_medium + tfidf + rerank=none` 的结果作为初始参考；但该引用只能作为参考 baseline，不能替代本 runner 生成的 frozen baseline，也不能作为最终验收依据。

注意：Doc2Dial gold eval 只能覆盖 `dmv / ssa / studentaid / va`，迁移到当前项目 runtime 时主要参考 `ssa / studentaid`。`irs / medicare` 仍需要 curated source-check case。

### 8.3 Claim grounding unit tests

建议新增：

```text
tests/test_claim_grounding.py
```

必须覆盖：

1. `extract_policy_claims` 能识别金额、期限、资格、例外条件。
2. 礼貌语、澄清句、流程句不会被当作 policy claim。
3. 每个 policy claim 缺 citation 时返回 `unsupported` 或 `not_verifiable`。
4. citation id 不在 retrieved hits 中时返回 `unsupported`。
5. claim 中的数字与 evidence 不一致时返回 `contradicted` 或 `unsupported`。
6. claim 漏掉关键条件时返回 `partially_supported`。
7. `revise_from_evidence` 不允许引入 evidence 外的新实体、数字、期限。
8. `max_repair_attempts` 生效，不会无限修复。
9. `audit_only` 模式只写 trace，不改 final answer。
10. `strict` 模式下 unresolved high-risk claim 会拒答。
11. 当 verifier 返回 `needs_retrieval_repair` 时，claim repair 不得自己检索。
12. 当 retrieved evidence 为空时，repair 只能拒答或澄清，不能编造补全。

### 8.4 Claim grounding eval runner tests

建议新增：

```text
src/eval/claim_grounding_eval_runner.py
data/eval/claim_grounding_v1.jsonl
data/eval/claim_grounding_v1_schema.md
```

测试命令：

```powershell
.venv_full_ml_cleanroom\Scripts\python.exe -m unittest tests.test_claim_grounding
.venv_full_ml_cleanroom\Scripts\python.exe -m src.eval.claim_grounding_eval_runner --cases data\eval\claim_grounding_v1.jsonl --verifier-backend rules --repair-backend template --metrics-out reports\experiments\claim_grounding_v1_rules_report.csv --details-out reports\experiments\claim_grounding_v1_rules_details.jsonl
```

Runner 输出必须包含：

- 每条 case 的 extracted claims。
- 每个 claim 的 `support_status`。
- 是否执行 repair。
- repair 前后 answer。
- final action：`final / revised_final / clarify / no_evidence_refusal`。
- 汇总 metrics。

第一版运行方式：

1. 先在已有 answer 输出上跑 `audit_only`，只写 per-claim verdict。
2. 用 `rag_answer_level_v1` 里的四域 case 生成初始 claim grounding smoke，但不能把它当完整 entailment gold。
3. 手工补至少 20 条 `claim_grounding_v1` curated case，覆盖 wrong citation、数字矛盾、条件缺失、unsupported 和 non-policy sentence。
4. 只有 audit metrics 稳定后，才在高风险 domain 上试 `repair`。

### 8.5 End-to-end sequencing tests

新增端到端测试必须证明顺序正确：

```text
query
-> retrieval repair loop
-> answer generation
-> claim grounding audit/repair
```

必须覆盖：

1. retrieval weak 且 query 缺对象：先 history contextualization，再 claim verifier。
2. retrieval weak 但 query 自足：先 rewrite，再 claim verifier。
3. retrieval 三次仍无可靠证据：直接 no-evidence refusal，不进入 answer claim repair。
4. retrieval 找到证据但 answer 写出额外 unsupported detail：claim verifier 能拦截。
5. claim verifier 发现 unsupported 后，只基于已有 evidence 修窄答案。
6. 修复后仍 unsupported 的 high-risk claim：`strict` 模式拒答。

### 8.6 Regression tests

Claim-level grounding 不能破坏已有能力。每次接入 runtime 前必须跑：

```powershell
.venv_full_ml_cleanroom\Scripts\python.exe -m src.runtime.cli eval-review --embedding-backend tfidf --agent-backend native --response-mode template --orchestration classic
.venv_full_ml_cleanroom\Scripts\python.exe -m src.runtime.cli eval-review --embedding-backend tfidf --agent-backend native --response-mode template --orchestration langgraph
.venv_full_ml_cleanroom\Scripts\python.exe -m src.eval.rag_answer_level_eval_runner --embedding-backend tfidf --agent-backend native --response-mode template --query-rewrite-backend rules --rerank-backend none
.venv_full_ml_cleanroom\Scripts\python.exe -m src.eval.claim_grounding_eval_runner --cases data\eval\claim_grounding_v1.jsonl --verifier-backend rules --repair-backend template --metrics-out reports\experiments\claim_grounding_v1_rules_report.csv --details-out reports\experiments\claim_grounding_v1_rules_details.jsonl
```

验收要求：

| 检查 | 要求 |
|---|---|
| `eval-review` | 不低于现有 deterministic review baseline |
| `rag_answer_level_v1` | `overall_answer_pass_rate` 不下降 |
| claim grounding eval | 按 `domain`、`case_category`、`risk_level` 三个维度分别报告分母、通过数和失败数；不得只报总体均值 |
| high-risk strict mode | unresolved high-risk unsupported claim 必须拒答；同时报告拒答分母和 `over_refusal_rate` |
| latency | 报告 `avg_latency_ms` 和 `p95_latency_ms`，并区分 retrieval repair latency、claim verifier latency、total runtime latency |
| retrieval repair single-turn eval | `retrieval_repair_single_turn_repair_report.csv` 必须对比 `retrieval_repair_single_turn_baseline_report.csv`；`span_hit@20` 不下降，`delta_span_mrr >= -0.01`，且 standalone 子集 `unnecessary_history_rate = 0` |
| retrieval repair context eval | `retrieval_repair_context_report.csv` 必须对比 `retrieval_repair_context_baseline_report.csv`；trace 完整，baseline/current 同源，报告 `span_hit@20`、`span_mrr`、`history_resolution_accuracy`、`wrong_history_injection_rate` 和 failure slice |

所有指标表必须显式写出 denominator，例如 `12/20`，不能只写百分比。`unsupported_claim_rate = 0` 只允许作为 hand-audited dev smoke 的通过条件，不能单独作为默认启用依据。

### 8.7 Latency 软门槛

第一版 rules backend 必须给出可判定的 latency 报告，不能只写“无明显增加”。

验收报告必须包含：

| 指标 | 必填内容 |
|---|---|
| `baseline_p95_ms` | 未开启 retrieval repair / claim grounding 时的 p95 |
| `current_p95_ms` | 当前实现开启对应功能后的 p95 |
| `delta_p95_ms` | `current_p95_ms - baseline_p95_ms` |
| `delta_p95_percent` | p95 相对增幅 |
| `accepted` | 是否接受该增量 |
| `latency_reason` | 超门槛时的原因说明 |

第一版软门槛：

1. rules backend 下 `claim_verifier_p95_ms <= 50ms`。
2. `retrieval_repair_total_p95` 增量必须满足以下任一条件：`delta_p95_percent <= 30%` 或 `delta_p95_ms <= 300ms`。
3. 如果超过上述门槛，验收报告必须解释原因、列出慢 case，并且不得默认开启。
4. latency 必须分开报告 retrieval repair、claim verifier、total runtime；不得只报总耗时。

## 9. 验收标准

第一阶段 retrieval repair 完成的最低标准：

1. 新增 shared helper，且 classic path 与 LangGraph path 都调用同一套 retrieval repair 逻辑。
2. 首次 retrieval attempt 使用 raw `request.query`，`query_rewrite_backend` 只在 D 阶段 repair rewrite 使用。
3. 新增 `query_sufficiency_check`、`history_resolution_check`、`contextualize_query` 和 retrieval attempt trace。
4. 最多 3 次 retrieval attempt 的上限被 unit test 覆盖。
5. `doc2dial_gold_retrieval_validation_v1` 上不低于当前 baseline。
6. `doc2dial_gold_retrieval_validation_context_v1` 上有独立报告，至少能暴露 history 补全是否有效。
7. 现有 `eval-review`、`rag_answer_level_v1`、agent dialogue eval 不回归，并且 `eval-review` 同时覆盖 `--orchestration classic` 和 `--orchestration langgraph`。

第二阶段 claim-level audit 完成的最低标准：

1. 新增 claim grounding schema、runner、unit tests。
2. 至少 20 条 curated claim-level eval case，覆盖四域和全部 failure 类型。
3. `rules` verifier 能稳定识别 citation 缺失、wrong citation、数字/期限矛盾、明显条件缺失。
4. `audit_only` 模式可以写 per-claim trace，不改变答案。
5. claim audit metrics 能和现有 answer-level eval 分开报告，不混成同一个指标。
6. 现有 `eval-review` 和 `rag_answer_level_v1` 不回归。

第三阶段 claim-level repair 完成的最低标准：

1. `repair` 模式可以把部分 unsupported claim 修窄或删除。
2. `strict` 模式对 unresolved high-risk policy claim 拒答。
3. repair 不触发新检索，不新增 evidence 外事实。
4. `over_refusal_rate` 被统计，不能只追求 unsupported claim 降低。

进入 `repair` 或 `strict` 前的最低标准：

1. hand-audited dev smoke 中 `unsupported_claim_rate = 0`，且必须写明分母、domain、case_category、risk_level。
2. `verifier_false_negative_rate = 0` on hand-audited high-risk slice，且至少覆盖 `numeric_overclaim`、`condition_missing`、`wrong citation`、`contradicted_claim`。
3. `over_refusal_rate <= 0.10`，并列出拒答样本，避免只靠 unsupported 降低来证明成功。
4. latency 同时报告 avg / p95，并满足 `### 8.7 Latency 软门槛`；超过门槛时不得默认开启。
5. `eval-review`、`rag_answer_level_v1`、retrieval repair single-turn/context eval 均不回归。
6. 默认启用必须另有 owner 复核记录；hand-audited dev smoke 通过只能允许进入局部高风险 `repair/strict` 试运行，不能直接全局默认开启。

## 10. 面试表述边界

可以说：

> 我把下一阶段拆成两个顺序：先做 bounded retrieval repair，解决“正确证据有没有进入上下文”；再做 claim-level grounding，解决“答案有没有忠实使用证据”。Claim verifier 第一版先 audit-only，不直接改答案；等 retrieval loop 稳定后，再对高风险政策问题启用 repair 或 strict。

不能说：

- 当前已经完成生产级 claim-level verifier。
- 有 citation 就等于 claim 被支持。
- verifier 在线上会对所有普通请求都跑重模型。
- LLM judge 结果等于独立人工专家评审。
- claim-level verifier 可以替代 retrieval repair。

## 11. 上下文压缩恢复清单 / Resume Checklist

### 当前路线

当前路线是两阶段，不得跳步：

```text
bounded retrieval repair
-> claim-level grounding audit
-> claim-level repair / strict
```

第一版实现策略是 shared helper 同步接入 classic 和 LangGraph。不能只改 LangGraph 后声称默认 runtime 已支持。

### 当前阶段

当前已经完成：

```text
E. retrieval repair full eval acceptance
F. claim-level grounding audit_only acceptance
G. claim-level repair / strict first-version acceptance
```

当前不得回退到 retrieval repair 设计讨论，也不得把 G 的 dev-smoke 通过解读为 `repair / strict` 可默认启用。

下一步不是继续扩大默认启用范围，而是补 failure slice：

```text
multi-claim answers
-> multi-citation mapping
-> full retrieved hit context instead of citation snippet only
-> local high-risk repair trial for medicare / irs
-> owner review before any default enablement
```

G 阶段仍必须保持默认关闭。`step_g_claim_repair_strict_acceptance.md` 只证明第一版 helper / eval runner / explicit CLI surface 可用，不能证明生产级默认开启。

### 必须读的文件

继续工作前必须先读：

- `docs/claim_level_grounding_repair_spec_zh.md`
- `docs/rag_agent_retrieval_loop_architecture_zh.md`
- `src/agents/base.py`
- `src/runtime/langgraph_flow.py`
- `src/runtime/agent_state.py`
- `src/runtime/config_loader.py`
- `src/runtime/cli.py`
- `src/runtime/grounding.py`
- `src/runtime/claim_grounding.py`
- `src/review/multiagent_review.py`
- `src/eval/claim_grounding_eval_runner.py`
- `configs/runtime/default.yaml`
- `data/eval/multiagent_review_v1.jsonl`
- `data/eval/claim_grounding_v1.jsonl`
- `data/eval/claim_grounding_v1_schema.md`
- `data/eval/doc2dial_gold_retrieval_validation_v1.jsonl`
- `data/eval/doc2dial_gold_retrieval_validation_context_v1.jsonl`
- `reports/multiagent_review_v1_report.csv`
- `reports/experiments/doc2dial_gold/doc2dial_gold_retrieval_summary_zh.md`
- `reports/experiments/retrieval_repair/step_e_retrieval_repair_eval_acceptance.md`
- `reports/experiments/claim_grounding/step_f_claim_audit_acceptance.md`
- `reports/experiments/claim_grounding/step_g_claim_repair_strict_acceptance.md`

### 必须先跑 / 先看的报告

实现或验收前必须先确认当前 baseline：

```powershell
.venv_full_ml_cleanroom\Scripts\python.exe -m src.runtime.cli eval-review --embedding-backend tfidf --agent-backend native --response-mode template --orchestration classic
.venv_full_ml_cleanroom\Scripts\python.exe -m src.runtime.cli eval-review --embedding-backend tfidf --agent-backend native --response-mode template --orchestration langgraph
.venv_full_ml_cleanroom\Scripts\python.exe -m src.eval.rag_answer_level_eval_runner --embedding-backend tfidf --agent-backend native --response-mode template --query-rewrite-backend rules --rerank-backend none
```

必须先看：

- `reports/multiagent_review_v1_report.csv`
- `reports/multiagent_review_v1_details.jsonl`
- `reports/experiments/rag_answer_level_v1_tfidf_report.csv`
- 如果重新运行默认 `rag_answer_level_eval_runner`，还要查看新生成的 `reports/experiments/rag_answer_level_v1_report.csv`
- `reports/experiments/doc2dial_gold/doc2dial_gold_retrieval_summary_zh.md`
- 后续新增的 `reports/experiments/retrieval_repair/*acceptance.md`
- 后续新增的 `reports/experiments/claim_grounding/*acceptance.md`
- `reports/experiments/claim_grounding_v1_rules_report.csv`
- `reports/experiments/claim_grounding_v1_rules_details.jsonl`

### 下一步入口

下一步是真正的后续改进入口，不再是 G 第一版实现：

1. 增加多 claim / 多 citation curated cases，验证一个答案里多个 policy claims 的 repair 不互相污染。
2. 在 engine 层优先传 full retrieved hit content，而不是只用 citation snippet 做 claim repair evidence。
3. 为 `medicare / irs` 建一个更小的 high-risk local trial，不直接覆盖 `ssa / studentaid`。
4. 把 `strict_refusal` 的中文用户可见文案接入模板，不只保留英文内部 smoke 文案。
5. 增加 owner review gate；没有 owner 复核前，`--claim-grounding-mode repair|strict` 只能作为显式实验开关。
6. 若后续引入 NLI 或 LLM judge，必须新增独立 backend 和 judge calibration report，不能替换当前 deterministic baseline 后直接 claim 更强。

### 禁止跳过的门槛

- 没有 classic + LangGraph 双路径验收，不得 claim 默认 runtime 支持。
- 没有 retrieval attempt trace，不得进入 claim repair。
- 没有 `audit_only` per-claim details，不得开启 `repair`。
- 没有 `over_refusal_rate`，不得把 unsupported 降低当成功。
- 没有分母、domain、case_category、risk_level、avg/p95 latency，不得报告为可默认启用。
- `unsupported_claim_rate = 0` 只限 hand-audited dev smoke，不得单独作为上线或默认启用依据。
