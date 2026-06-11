# RAG Agent 检索修复链路架构

日期：2026-06-02

## 1. 目标

这份文档整理一个可实现的 Agent/RAG 链路：

```text
先用当前 query 检索
-> 如果证据置信度足够，直接进入答案生成
-> 如果证据置信度不够，读取相关历史对话并补全 query 后再检索
-> 如果仍然不够，再调用 LLM 做检索 query rewrite
-> 如果仍然不够，根据原因澄清或拒答
```

这个结构不是开放式无限 ReAct，而是一个有边界的 retrieval repair loop。第一版最多允许 3 次检索：

1. 当前 query 检索。
2. history 补全后的 query 检索。
3. LLM rewrite 后的 query 检索。

## 2. 总体架构

推荐把系统拆成两层：

```text
User query
-> Tool Router / Action Router
-> RAG Retrieval Path
-> Information Gathering
-> Answer Generation
-> Grounding Verify
-> Final Answer / Clarify / Refuse
```

如果用户问的是政策知识问题，`tool_router` 选择 `retrieve_policy`，然后进入本文档的 RAG Retrieval Path。

如果用户问的是个人状态、贷款服务商、申请进度等，需要外部工具，`tool_router` 先选择对应工具，工具结果也要进入 Information Gathering，不要直接绕过生成最终答案。

## 3. 节点与工具职责

| 阶段 | 节点 / 工具 | 输入 | 输出 | 作用 |
|---|---|---|---|---|
| 入口 | `receive_query` | user query, dialog history | `AgentState` | 初始化状态。 |
| 路由 | `tool_router` | query, history, available tools | `action` | 判断走政策检索、状态工具、澄清、人工转接或 no-tool。 |
| 第一次检索 | `retrieve_current_query` | original query | retrieval hits | 不改写、不补历史，先用当前问题检索。 |
| 证据判断 | `evaluate_retrieval_evidence` | query, hits, score, metadata | `evidence_status` | 判断证据是否足够支撑回答。线上不能用 gold span。 |
| 自足性判断 | `query_sufficiency_check` | original query | missing slots | 判断当前 query 是否缺对象、领域、问题 facet。 |
| 历史解析 | `history_resolution_check` | query, history, missing slots | resolved slots | 判断历史能不能补齐当前 query 缺的信息。 |
| 历史补全 | `contextualize_query` | query, resolved history slots | contextualized query | 只补齐指代和省略，不新增无依据事实。 |
| 第二次检索 | `retrieve_contextual_query` | contextualized query | retrieval hits | 用补全后的 query 再检索。 |
| LLM 改写 | `llm_query_rewrite` | original query, optional context, failed hits | rewritten query | 解决术语不匹配、口语化、缩写、拼写问题。 |
| 第三次检索 | `retrieve_rewritten_query` | rewritten query | retrieval hits | 用改写 query 最后检索一次。 |
| 上下文汇总 | `information_gathering` | hits, tool observations, history | answer context | 把检索证据和工具结果整理成生成器输入。 |
| 生成 | `answer_generation` | query, answer context | draft answer | 只基于 evidence / tool observation 回答。 |
| 验证 | `grounding_verify` | draft answer, citations | supported / unsupported | 检查答案是否被引用证据支撑。 |
| 终止 | `clarify_or_refuse` | failure reason | clarify / refuse | 缺必要信息则澄清；知识库无证据则拒答。 |

## 4. 推荐流程图

```mermaid
flowchart TD
    A["User query + dialog history"] --> TR["tool_router"]
    TR --> D{"action"}

    D -->|retrieve_policy| R1["retrieve_current_query"]
    D -->|status tool| EXT["call external status tool"]
    D -->|missing tool args| CL["clarify"]
    D -->|handoff| H["handoff"]

    EXT --> OBS["tool observation"]
    OBS --> IG["information_gathering"]

    R1 --> E1["evaluate_retrieval_evidence"]
    E1 -->|enough| ROBS["retrieval observation"]
    E1 -->|weak| QS["query_sufficiency_check"]

    QS -->|missing object or facet| HR["history_resolution_check"]
    QS -->|standalone but term mismatch| RW["llm_query_rewrite"]
    QS -->|clear but no source| NOE["no_evidence_refusal"]

    HR -->|history can resolve| CQ["contextualize_query"]
    HR -->|history cannot resolve| CL

    CQ --> R2["retrieve_contextual_query"]
    R2 --> E2["evaluate_retrieval_evidence"]
    E2 -->|enough| ROBS
    E2 -->|still weak| RW

    RW --> R3["retrieve_rewritten_query"]
    R3 --> E3["evaluate_retrieval_evidence"]
    E3 -->|enough| ROBS
    E3 -->|missing user info| CL
    E3 -->|no reliable source| NOE

    ROBS --> IG
    IG --> GEN["answer_generation"]
    GEN --> GV["grounding_verify"]
    GV -->|supported| FINAL["final answer"]
    GV -->|unsupported| FIX["revise from evidence once"]
    FIX --> GV2["grounding_verify"]
    GV2 -->|supported| FINAL
    GV2 -->|still unsupported| NOE
```

## 5. 每一步怎么判断是否继续

### 5.1 第一次检索后

先用原始 query 检索，原因是避免一开始就被历史或 rewrite 带偏。

通过条件可以先用弱信号组合：

```text
top hit raw score 达到 domain threshold
top hits 中包含 query 的核心对象或同义词
top hits 的 domain/source 合理
top hits 能形成可引用 evidence
BM25 / dense / rerank 信号没有明显冲突
```

如果满足，进入 `information_gathering`。

如果不满足，进入 `query_sufficiency_check`。

### 5.2 什么时候读取 history

不要因为分数低就无脑读取历史。只有当前 query 缺槽位时才读取。

典型情况：

```text
“那这个会罚钱吗？”
“这个还能申请吗？”
“刚才那个需要多久？”
“它和 Part B 有关系吗？”
```

这些 query 只有 facet，没有 policy object，需要历史补齐。

`history_resolution_check` 只回答一个问题：

> 历史里能不能明确补出当前 query 缺失的对象或条件？

如果能，进入 `contextualize_query`。

如果不能，进入 `clarify`。

### 5.3 什么时候 LLM rewrite

LLM rewrite 不负责补历史。它只处理表达和检索词不匹配。

适合 rewrite 的情况：

```text
用户说：晚注册会不会罚钱？
rewrite：Medicare Part B late enrollment penalty monthly premium 10%

用户说：欠税能不能分期还？
rewrite：IRS installment agreement online payment plan short-term long-term

用户说：COBRA 结束还能改药物计划吗？
rewrite：Medicare Part D Special Enrollment Period employer coverage COBRA
```

不适合 rewrite 的情况：

```text
用户说：这个怎么办？
历史里也看不出“这个”是什么。
```

这种应该澄清，而不是 rewrite。

## 6. `evaluate_retrieval_evidence` 不该怎么做

线上运行时不能用 gold span。gold span 只在离线 eval 里用。

线上不能这样判断：

```text
如果命中 gold span 就回答
否则重试
```

因为真实用户没有 gold span。

线上应该使用弱信号：

```text
retrieval raw score
RRF / BM25 / dense rank
top hit 和 query 的对象覆盖
domain/source 是否匹配
候选是否包含可引用句子
答案草稿是否能被 citation 支撑
```

离线 eval 才使用：

```text
span_hit@1
span_hit@5
span_hit@20
span_mrr
```

## 7. AgentState 建议

```json
{
  "original_query": "",
  "dialog_history": [],
  "tool_action": "retrieve_policy",
  "current_query": "",
  "query_sufficiency": {
    "is_standalone": true,
    "recognized_slots": {
      "domain": "",
      "policy_object": "",
      "question_facet": ""
    },
    "missing_slots": []
  },
  "history_resolution": {
    "history_can_resolve": false,
    "resolved_slots": {},
    "used_history_turn_ids": []
  },
  "contextualized_query": "",
  "rewritten_query": "",
  "retrieval_attempts": [],
  "retrieved_docs": [],
  "evidence_status": "unknown",
  "observations": [],
  "draft_answer": "",
  "grounding_status": "",
  "final_answer": "",
  "next_action": ""
}
```

`retrieval_attempts` 建议记录：

```json
{
  "attempt_id": 1,
  "attempt_type": "current_query",
  "query": "",
  "reason": "initial retrieval",
  "retrieval_backend": "hybrid_rrf",
  "rerank_backend": "cross_encoder_fused",
  "top_hits": [],
  "evidence_status": "weak",
  "next_action": "history_resolution_check"
}
```

## 8. 工具 / 节点边界

| 名称 | 类型 | 是否 LLM | 边界 |
|---|---|---:|---|
| `tool_router` | 决策节点 | 可以是规则或 SFT router | 只决定动作类型，不做检索细节。 |
| `retrieve_policy` | 内部检索工具 | 否 | BM25 / dense / hybrid / rerank。 |
| `evaluate_retrieval_evidence` | 判断节点 | 第一版尽量规则化 | 不使用 gold span，不生成答案。 |
| `query_sufficiency_check` | 判断节点 | 可规则化 | 只看当前 query 缺什么。 |
| `history_resolution_check` | 判断节点 | 可规则化或 LLM | 只判断历史能否补齐缺失槽位。 |
| `contextualize_query` | 改写节点 | 可规则化或 LLM | 只补历史指代，不新增政策事实。 |
| `llm_query_rewrite` | 改写节点 | 是 | 只改检索表达，不改变用户意图。 |
| `answer_generation` | 生成节点 | 是 | 只能使用 assembled context。 |
| `grounding_verify` | 审核节点 | 规则 / LLM judge 可选 | 检查答案是否被 evidence 支撑。 |

## 9. 关键约束

1. 最多 3 次检索：原始 query、history 补全 query、LLM rewrite query。
2. history 只在 query 缺对象或条件时使用。
3. rewrite 只处理术语不匹配，不负责补历史。
4. 每次检索必须写 trace。
5. 工具结果和检索结果都先进入 `information_gathering`，不要直接各自生成最终答案。
6. 没有可靠 evidence 时，不允许生成政策细节。
7. 如果缺用户信息，澄清；如果问题清楚但知识库无证据，拒答。
8. 第一版不做开放式 ReAct，不允许模型自由发明 action。

## 10. 最小可实现版本

第一版可以只做这条链：

```text
retrieve_current_query
-> evaluate_retrieval_evidence
-> query_sufficiency_check
-> history_resolution_check
-> contextualize_query
-> retrieve_contextual_query
-> evaluate_retrieval_evidence
-> llm_query_rewrite
-> retrieve_rewritten_query
-> evaluate_retrieval_evidence
-> answer / clarify / refuse
```

先不接外部状态工具，不接复杂 planner。

等这条链的 trace 和 eval 跑通后，再把入口接到 `tool_router`：

```text
tool_router
-> retrieve_policy
-> retrieval repair loop
```

这样项目叙述会更清楚：先把 RAG 检索修复链路做好，再把它作为 Agent 的一个 action 接进更大的工具路由框架。

