# D02 Routed Runtime Retrieval Scorecards

```yaml
stage_id: D02_routed_runtime_retrieval_scorecards
objective: connect aligned runtime top_hits to existing Doc2Dial gold doc/span metrics and produce failure attribution
depends_on:
  - D01_aligned_router_eval_dataset
```

## 目标

建立三张表：

1. `Oracle Retrieval Scorecard`
2. `Routed Runtime Retrieval Scorecard`
3. `Failure Attribution Report`

不要重新标注 Doc2Dial retrieval gold。复用已有 `doc_id + span_ids` strict hit 逻辑。

## Source Files

必读：

- `data/eval/doc2dial_gold_retrieval_validation_v1.jsonl`
- `src/eval/doc2dial_gold_utils.py`
- `src/runtime/engine.py`
- `src/runtime/langgraph_flow.py` 可按需读取 trace 差异
- `configs/runtime/doc2dial_aligned.yaml`
- `configs/domains_doc2dial_runtime/*.yaml`
- `docs/eval_dataset_build/04_runner_adapter_and_report_output.md`

已有可复用逻辑：

- `first_span_rank()`
- `first_doc_rank()`
- `compute_gold_metrics()`
- `hit_payload()`

## Table 1: Oracle Retrieval Scorecard

用途：测检索器本身上限。

```text
gold_domain + query -> retriever -> top_hits -> gold doc/span hit
```

这就是当前 Doc2Dial retrieval eval 的主体形态。

输出字段：

```yaml
case_count:
span_hit_at_1:
span_hit_at_5:
span_hit_at_10:
span_hit_at_20:
span_mrr:
doc_hit_at_1:
doc_hit_at_20:
wrong_doc_top1_rate:
empty_result_rate:
p95_latency_ms:
```

Implemented output:

```text
reports/experiments/aligned_runtime_retrieval_v1/oracle_scorecard.csv
```

## Table 2: Routed Runtime Retrieval Scorecard

用途：测真实 runtime。

```text
query
-> router
-> selected domain
-> query rewrite
-> runtime retriever
-> top_hits
-> gold doc/span hit
```

它回答的问题是：

> 真实系统从用户输入开始，最后有没有把 gold evidence 找出来？

输出字段：

```yaml
run_id:
case_id:
gold_domain:
predicted_domain:
route_correct:
router_confidence:
original_query:
rewrite_query:
used_tool:
top_hits:
routed_span_rank:
routed_doc_rank:
routed_hit_at_1:
routed_hit_at_20:
latency_ms:
trace_ref:
```

Implemented output:

```text
reports/experiments/aligned_runtime_retrieval_v1/routed_scorecard.csv
reports/experiments/aligned_runtime_retrieval_v1/predictions.jsonl
reports/experiments/aligned_runtime_retrieval_v1/details.jsonl
```

## Table 3: Failure Attribution Report

用途：解释失败原因，而不是只报一个总分。

输出字段：

```yaml
case_id:
gold_domain:
predicted_domain:
route_correct:
oracle_domain_hit_at_20:
routed_hit_at_20:
oracle_span_rank:
routed_span_rank:
query_only_span_rank:
rewrite_span_rank:
rewrite_gain_or_harm:
gold_chunk_covered:
primary_failure_layer:
contributing_failure_layers:
failure_tags:
notes:
```

Implemented output:

```text
reports/experiments/aligned_runtime_retrieval_v1/failure_attribution.jsonl
```

## 关键归因逻辑

优先级：

| Condition | primary_failure_layer | Explanation |
| --- | --- | --- |
| `gold_chunk_covered == false` | `chunk_index` | gold span 没被当前 chunking 覆盖，retriever 无法命中 |
| `route_correct == false` | `router` | 进入错误 domain，下游检索不可归责 |
| `oracle_domain_hit_at_20 == false` | `retriever` | 即使给对 domain，retriever 也找不到 |
| `oracle_domain_hit_at_20 == true` and `routed_hit_at_20 == false` and rewrite hurts | `query_rewrite` | route 正确但 rewrite 破坏检索 |
| pre-rerank hit but post-rerank miss | `reranker` | reranker demote/drop gold |
| routed hit exists but final citation missing | `citation` | retrieval 成功，但引用链断了 |

本阶段先实现或设计前四项；`reranker` 和 `citation` 字段保留。

## Conditional Metrics

正式报告至少要有：

```yaml
overall_routed_span_hit_at_20:
route_accuracy:
span_hit_at_20_given_route_correct:
oracle_span_hit_at_20:
routed_minus_oracle_gap:
rewrite_harm_rate:
gold_chunk_coverage_rate:
primary_failure_layer_distribution:
```

解释方式：

- `oracle_span_hit_at_20` 是检索器上限。
- `overall_routed_span_hit_at_20` 是真实系统效果。
- `span_hit_at_20_given_route_correct` 排除 router 错误后看 retrieval。
- `routed_minus_oracle_gap` 越大，说明 router/rewrite/runtime glue 损失越大。

## Acceptance Criteria

D02 完成时必须满足：

- Routed runtime runner 使用 `configs/runtime/doc2dial_aligned.yaml`。
- runtime trace 能提取 `predicted_domain`、`rewrite_query`、`top_hits`。
- hit 逻辑复用 `doc_id + span_ids overlap`。
- oracle 和 routed scorecard 分开输出。
- failure attribution 每个失败 case 有一个 primary layer。
- route 错误不归因到 retriever。
- 不把 generation quality 写入 retrieval scorecard。
- Oracle、routed、failure attribution 的正式结果必须汇总到统一 `eval_report_v1`。
- 没有 `track/domain_set_id/case_set_id/metric_type/gate_status/owner_layer/source_path` 的报告不能进入 G05。

## Verification Commands

```powershell
.venv_full_ml_cleanroom\Scripts\python.exe -m py_compile src\eval\aligned_runtime_retrieval_runner.py
.venv_full_ml_cleanroom\Scripts\python.exe -m src.eval.aligned_runtime_retrieval_runner --cases data/eval/doc2dial_gold_retrieval_validation_v1.jsonl --runtime-config configs/runtime/doc2dial_aligned.yaml --output-dir reports/experiments/aligned_runtime_retrieval_v1 --run-id aligned_runtime_retrieval_v1 --top-k 20
.venv_full_ml_cleanroom\Scripts\python.exe -m json.tool reports\experiments\aligned_runtime_retrieval_v1\report.json
.venv_full_ml_cleanroom\Scripts\python.exe -m pytest tests\test_aligned_runtime_retrieval_runner.py
```

## 2026-06-15 Extension: Routed Runtime Retrieval Ablation

新增 D02 ablation 输出，用同一个 `aligned_runtime_retrieval_runner` 比较四个检索变体：

- `tfidf`
- `bm25_only`
- `dense_only`
- `hybrid_rrf`

固定 router 约束：

- 四个 retrieval variant 全部使用 `configs/runtime/doc2dial_aligned.yaml` 中的 `router_backend: keyword_tfidf` 和 `router_embedding_backend: tfidf`。
- ablation runner 只允许改变后端检索字段：`embedding_backend`、`retrieval_variant`、`sentence_transformer_model`。
- ablation runner 不允许改变 router 字段；如果四个 variant 的 `route_accuracy` 不一致，本次结果不能解释为“检索消融”。
- 当前正式运行中四个 variant 的 `route_accuracy` 均为 `0.781910`，因此本轮分数可解释为固定 router 后的 retrieval ablation。

实现边界：

- 四个 variant 共用同一 case set、router、rewrite、runtime retrieval runner、`doc_id + span_ids overlap` hit rule。
- 单个 variant 子目录输出 diagnostic report，避免多个子报告被误当成 D02 formal 主门槛。
- 外层 aggregate report 才是 formal `eval_report_v1`，用于 G05 aligned_main ingestion。
- 不测 generation quality，不测 reranker quality；`rerank_backend` 保持 `none`。

新增实现：

```text
src/eval/aligned_runtime_retrieval_ablation_runner.py
```

正式输出：

```text
reports/experiments/aligned_runtime_retrieval_ablation_v1/comparison.csv
reports/experiments/aligned_runtime_retrieval_ablation_v1/report.json
reports/experiments/aligned_runtime_retrieval_ablation_v1/manifest.json
reports/experiments/aligned_runtime_retrieval_ablation_v1/<variant>/predictions.jsonl
reports/experiments/aligned_runtime_retrieval_ablation_v1/<variant>/details.jsonl
reports/experiments/aligned_runtime_retrieval_ablation_v1/<variant>/scores.jsonl
reports/experiments/aligned_runtime_retrieval_ablation_v1/<variant>/failure_attribution.jsonl
```

正式运行命令：

```powershell
.venv_full_ml_cleanroom\Scripts\python.exe -m src.eval.aligned_runtime_retrieval_ablation_runner --cases data/eval/doc2dial_gold_retrieval_validation_v1.jsonl --runtime-config configs/runtime/doc2dial_aligned.yaml --output-dir reports/experiments/aligned_runtime_retrieval_ablation_v1 --run-id aligned_runtime_retrieval_ablation_v1 --top-k 20
```

当前正式结果摘要：

| variant | routed span hit@20 | oracle span hit@20 | route accuracy |
| --- | ---: | ---: | ---: |
| `tfidf` | `0.530854` | `0.676247` | `0.781910` |
| `bm25_only` | `0.506340` | `0.650888` | `0.781910` |
| `dense_only` | `0.322908` | `0.409129` | `0.781910` |
| `hybrid_rrf` | `0.507185` | `0.646661` | `0.781910` |

Scorecard ingestion validation:

```text
reports/experiments/aligned_runtime_retrieval_fixed_router_ingestion_manifest_v1.yaml
reports/experiments/aligned_extension_ingestion_manifest_v1.yaml
```

当前结论：在固定 `keyword_tfidf` router 的前提下，`tfidf` retriever 的 routed/oracle hit@20 最高；`hybrid_rrf` 与 `bm25_only` 接近但没有超过 `tfidf`；`dense_only` 当前明显较弱。
