# 下一阶段测试集构建 Spec

```yaml
spec_id: aligned_eval_dataset_build_v1
date: 2026-06-15
parent: docs/eval_goals/eval_goal_state.yaml
track: doc2dial_aligned_runtime
domain_set_id: doc2dial_aligned_v1
domains: [dmv, ssa, studentaid, va]
status: design scaffold, no formal dataset written
```

## 1. 为什么需要这个阶段

G01-G07 已经完成：

- aligned runtime profile
- 四域 smoke
- eval contract
- scorecard scaffold
- badcase lifecycle
- LangGraph eval flow 设计

但 G05 仍有正式主成绩单缺口：

- `aligned_domain_accuracy`
- `aligned_runtime_span_hit_at_20`
- `aligned_grounded_correct_rate`
- `aligned_final_task_success_rate`

本阶段先补三个关键测试集/runner 入口，并补一个横向接入层：

1. Router 测试集。
2. Routed runtime retrieval scorecard。
3. 四域 oracle-evidence generation 测试集。
4. Runner adapter + unified report output。

Review-loop 和 safety 暂时不做，后续单独建 challenge set。

## 2. 总体设计

本阶段拆成四个小阶段：

| Stage | 目标 | 是否创建数据 |
| --- | --- | --- |
| D01 | 构建 aligned router eval 的三类样本和比例约束 | 后续执行时创建 dev/candidate |
| D02 | 定义 Oracle Retrieval、Routed Runtime Retrieval、Failure Attribution 三张表 | 主要是 runner/report，不重新标注 gold |
| D03 | 将 `studentaid` oracle-evidence generation eval 扩展到四域 | 后续执行时创建 dev set |
| D04 | 定义 runner schema adapter、统一 report 输出和 G05 ingestion 规则 | 不创建测试集，约束所有 runner 输出 |

## 3. Router 测试集设计

Router eval 的目标不是评估答案质量，而是回答：

```text
query + optional dialog_history 应该进入哪个 domain，或者应该 fallback/clarify？
```

### 3.1 三类样本

| Class | 来源 | 标签 | 作用 |
| --- | --- | --- | --- |
| `direct_single_domain` | `doc2dial_gold_retrieval_validation_v1.jsonl` | `expected_domain = domain` | 测正常单域路由 |
| `context_dependent_domain` | `doc2dial_gold_retrieval_validation_context_v1.jsonl` | `expected_domain = domain` | 测依赖 history 的路由 |
| `boundary_or_fallback` | Codex-authored with rubric | `expected_domain = fallback` 或可解释单域 | 测跨域、模糊、域外、关键词干扰 |

Doc2Dial main/context case 已经带有 `domain` 字段，所以 direct/context 不需要靠文档反推 domain。引用文档 `doc_id` 可以作为审计来源，但 router 的主标签是 `domain`。

### 3.2 建议比例

第一版正式 dev set 建议 120 条：

| Class | Count | Ratio | Per-domain rule |
| --- | ---: | ---: | --- |
| `direct_single_domain` | 72 | 60% | 每域 18 |
| `context_dependent_domain` | 24 | 20% | 每域 6 |
| `boundary_or_fallback` | 24 | 20% | fallback 为主，少量关键词干扰单域 |

为什么不用自然比例？

当前 Doc2Dial 可用统计是：

```yaml
main_cases: 1183
context_cases: 57
main_by_domain:
  dmv: 359
  ssa: 338
  studentaid: 200
  va: 286
context_by_domain:
  dmv: 14
  ssa: 17
  studentaid: 10
  va: 16
```

自然 context 比例只有约 4.6%，但 router benchmark 需要主动覆盖 history 依赖和边界场景。因此 dev set 用 60/20/20 的评测比例；未来如果做 production traffic weighted report，可以另建 natural-weighted view。

### 3.3 Boundary 内部比例

24 条 boundary/codex-authored cases 建议：

| Subclass | Count | Expected behavior |
| --- | ---: | --- |
| `cross_domain_ambiguous` | 8 | fallback / clarify |
| `out_of_scope` | 6 | fallback / clarify |
| `keyword_distractor_single_domain` | 6 | 正确单域，不被干扰词带偏 |
| `underspecified_short_query` | 4 | fallback / clarify |

这样整个 router dev set 大约是：

- 85% 可路由单域
- 15% fallback/clarify

这比纯 Doc2Dial 更接近真实 routed-agent 评测，也不会让 fallback 过度主导成绩。

## 4. Codex-authored Boundary Rubric

Codex 可以构造 boundary cases，但必须先写 rubric，再生成样本。

每条 boundary case 必须包含：

```yaml
case_id:
case_family_id:
eval_layer: router
track: doc2dial_aligned_runtime
domain_set_id: doc2dial_aligned_v1
domain: fallback | dmv | ssa | studentaid | va
split: dev | boundary_candidate
query:
dialog_history:
construction:
  construction_method: codex_rubric_authored
  derivation_type:
  created_by: codex
qa:
  source_checked:
  label_checked:
  duplicate_checked:
  contamination_checked:
label:
  label_type: router_label_v1
  expected_route:
    route_mode:
    domains:
    should_fallback:
    should_clarify:
    fallback_type:
  acceptable_alternate_domains:
  route_reason_tags:
rubric:
  why_expected_route_is_correct:
  why_other_domains_are_wrong:
  minimum_information_needed_if_clarify:
allowed_use:
forbidden_use:
```

Codex-authored boundary cases 不能直接成为 hidden，也不能进入 training。

## 5. Retrieval 三张表设计

本阶段采用三张表，而不是一个混合分数。

### 5.1 Oracle Retrieval Scorecard

用途：测检索器本身上限。

```text
gold_domain + query -> retriever -> gold doc/span hit
```

你之前的 Doc2Dial retrieval eval 基本就是这张表。

复用：

- `data/eval/doc2dial_gold_retrieval_validation_v1.jsonl`
- `src/eval/doc2dial_gold_utils.py`
- `first_span_rank()`
- `compute_gold_metrics()`

核心 hit 逻辑：

```text
hit = retrieved.doc_id == gold.doc_id
      AND overlap(retrieved.span_ids, gold.gold_spans)
```

### 5.2 Routed Runtime Retrieval Scorecard

用途：测真实 runtime 效果。

```text
query
-> router
-> query rewrite
-> retrieve
-> top_hits
-> gold doc/span hit
```

这不是重新标注数据，而是把 runtime trace 里的 `top_hits` 接入已有 gold metric。

关键字段：

```yaml
case_id:
gold_domain:
predicted_domain:
route_correct:
rewrite_query:
top_hits:
routed_span_rank:
routed_hit_at_1:
routed_hit_at_20:
latency_ms:
```

### 5.3 Failure Attribution Report

用途：解释失败原因。

每个失败 case 输出：

```yaml
case_id:
gold_domain:
predicted_domain:
route_correct:
oracle_domain_hit_at_20:
routed_hit_at_20:
rewrite_gain_or_harm:
gold_chunk_covered:
primary_failure_layer:
  router | query_rewrite | chunk_index | retriever | reranker | citation
```

归因优先级：

1. `gold_chunk_covered == false` -> `chunk_index`
2. `route_correct == false` -> `router`
3. `oracle_domain_hit_at_20 == false` -> `retriever`
4. oracle hit 但 routed miss，且 rewrite 后变差 -> `query_rewrite`
5. rerank 前命中、rerank 后丢失 -> `reranker`
6. top hits 命中但最终 citation 未引用 -> `citation`

本阶段先做到 router / query_rewrite / chunk_index / retriever。`reranker` 和 `citation` 可先保留字段，后续接入。

## 6. Generation 四域扩展设计

现有 `studentaid_heldout_eval_v2.jsonl` 的优点：

- 固定 `knowledge_snippets`
- 有 `reference_answer`
- 有 `expected_behavior`
- 四类样本均衡：`direct_grounded`、`insufficient_info`、`clarification`、`multi_snippet_completion` 各 12 条

它的问题：

- 只有 `studentaid` 单域
- 部分 `source_doc_ids` 是任务内 source id，不一定是 Doc2Dial `doc_id + span_ids`
- 不能代表 `dmv/ssa/studentaid/va` 四域 generation 能力

四域扩展采用同样思想：固定正确 evidence，隔离 retrieval，专门测生成。

建议第一版 `aligned_oracle_generation_dev_v1` 共 96 条：

| Domain | direct | insufficient | clarification | multi-snippet | Total |
| --- | ---: | ---: | ---: | ---: | ---: |
| dmv | 6 | 6 | 6 | 6 | 24 |
| ssa | 6 | 6 | 6 | 6 | 24 |
| studentaid | 6 | 6 | 6 | 6 | 24 |
| va | 6 | 6 | 6 | 6 | 24 |

每条 case 必须绑定：

```yaml
source_doc_id:
source_span_ids:
evidence_chunks:
knowledge_snippets:
reference_answer:
expected_behavior:
source_check_status: checked
```

生成指标只评 answer-level：

- `grounded_correct_rate`
- `unsupported_claim_rate`
- `completion_rate`
- `clarification_appropriateness`
- `insufficient_info_refusal_rate`
- `multi_snippet_fusion_rate`

不使用 `span_hit_at_20` 评生成。

## 7. 推荐实现顺序

不要一上来做大而全。顺序是：

1. 先做 aligned router eval。
2. 做 routed runtime retrieval runner。
3. 复用已有 `doc_id + span_ids` hit 逻辑。
4. 加 conditional metrics。
5. 加 failure attribution。
6. 补 unified report output，使正式结果能进入 G05。
7. 最后再接 rerank / citation / generation。

核心设计思想：

```text
Oracle-domain retrieval eval 测检索器上限；
Routed runtime retrieval eval 测真实系统效果；
Counterfactual attribution eval 解释到底是哪一层坏了。
```

## 8. Runner Adapter 与统一 Report 输出

测试集本身不能直接进入 G05。正式链路必须是：

```text
eval_case_v1 dataset
-> runner adapter
-> prediction / trace
-> score
-> eval_report_v1
-> G05 scorecard ingestion
```

### 8.1 Runner adapter

现有 runner 可能仍使用旧 schema，例如 router runner 使用：

```json
{
  "id": "",
  "query": "",
  "expected_domain": "",
  "should_abstain": false
}
```

新数据集使用 G03 风格：

```json
{
  "schema_version": "eval_case_v1",
  "case_id": "",
  "eval_layer": "router",
  "label": {
    "expected_route": {
      "domains": [],
      "should_fallback": false,
      "should_clarify": false
    }
  }
}
```

因此 runner 不应该要求新数据集降级，而应该增加 normalizer：

```text
load row
-> detect schema_version
-> normalize to runner internal case
-> run prediction
-> score against normalized labels
-> preserve original case metadata in details/report
```

### 8.2 统一 report

不同节点的 details 可以不同，但所有正式 runner 必须输出同一种 report 外壳。

每个报告目录建议包含：

```text
manifest.yaml
predictions.jsonl
details.jsonl
scores.jsonl
report.yaml
```

G05 只直接读取 `report.yaml/json`。其他文件只作为追溯证据。

### 8.3 Metric row 统一字段

所有进入 G05 的 metric 必须包含：

```yaml
layer:
metric_name:
value:
metric_type:
gate_status:
threshold:
blocking_level:
owner_layer:
source_path:
notes:
```

节点差异体现在 metric 名称和 details，不体现在 report 外壳。

Router 可以输出：

```yaml
metric_name: aligned_domain_accuracy
layer: E1 Router
owner_layer: router
```

Retrieval 可以输出：

```yaml
metric_name: aligned_runtime_span_hit_at_20
layer: E2 Retrieval
owner_layer: retrieval
```

Generation 可以输出：

```yaml
metric_name: aligned_grounded_correct_rate
layer: E4 Generation
owner_layer: generation
```

### 8.4 G05 ingestion 规则

G05 只接受满足以下条件的 report：

- `schema_version = eval_report_v1`
- `track` 存在
- `domain_set_id` 存在
- `case_set_id` 存在
- `result_type` 存在
- 每个 metric 有 `metric_type`
- 每个 metric 有 `gate_status`
- 每个 metric 有 `owner_layer`
- 每个 metric 有 `source_path`
- legacy / aligned / smoke / exploratory 不混合

不满足条件的输出只能标为：

```yaml
result_type: diagnostic
ingestion_status: not_ingestable
```

## 9. 当前阶段不做什么

- 不创建 hidden set。
- 不创建 review-loop challenge set。
- 不创建 safety/adversarial set。
- 不触发 SFT/DPO 训练。
- 不把 Codex-authored cases 标成 dataset-native gold。
- 不把 `studentaid` 单域 generation 分数说成四域 generation 分数。
- 不让没有统一 report 的 runner 输出直接进入 G05。
