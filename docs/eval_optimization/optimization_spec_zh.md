# 路由与召回优化总 Spec

```yaml
spec_id: aligned_router_retrieval_optimization_v1
date: 2026-06-15
status: documentation scaffold only
track: doc2dial_aligned_runtime
domain_set_id: doc2dial_aligned_v1
domains: [dmv, ssa, studentaid, va]
parent_eval_layer: docs/eval_dataset_build/dataset_build_state.yaml
```

## 1. 为什么现在要做优化

当前评测框架已经能回答三类问题：

1. D01：router 能不能进对 domain。
2. D02：真实 runtime 从 query 到 top hits 能不能找回 gold doc/span。
3. D03：给定 oracle evidence 后，generation 是否能生成合格答案。

现在看到的主要瓶颈在 D01/D02：

| Evidence | Current value | 解释 |
| --- | ---: | --- |
| D01 `keyword_tfidf.aligned_domain_accuracy` | `0.813725` | router 还有明显进错 domain 的空间 |
| D01 `keyword_tfidf.aligned_cross_domain_misroute_rate` | `0.156863` | 跨域误路由偏高 |
| D02 TF-IDF `oracle_span_hit_at_20` | `0.676247` | 给对 domain 后，retriever 上限仍不够高 |
| D02 TF-IDF `aligned_runtime_span_hit_at_20` | `0.530854` | 真实链路命中率比 oracle 上限低 |
| D02 fixed-router `route_accuracy` | `0.781910` | routed 下降中有一块来自 router |

所以成熟工程顺序不是继续堆 generation 或 review-loop，而是先对 routed retrieval path 做定点优化。

## 2. 总目标

本阶段目标：

```text
提高真实 routed runtime retrieval 的 gold doc/span hit@20。
```

拆成两个子目标：

1. Router target：减少进错 domain。
2. Retrieval target：给对 domain 时提高 gold span 进入 top hits 的概率。

## 3. 优化阶段

| Stage | 目标 | 产物类型 |
| --- | --- | --- |
| O01 | Router failure analysis | diagnostic report |
| O02 | Router input resolution ablation | diagnostic + formal aggregate report |
| O03 | Router keyword/profile/threshold tuning | selected router candidate |
| O04 | Retrieval failure analysis | diagnostic report + hard-case candidate subset |
| O05 | Retrieval query construction ablation | diagnostic + formal aggregate report |
| O06 | Search text field construction ablation | diagnostic + formal aggregate report |
| O07 | Chunk / index / candidate depth ablation | diagnostic + formal aggregate report |
| O08 | Hybrid / reranker / final routed gate | selected retriever candidate |

## 4. Router 三步

### O01：先切 router failure

要回答：

- router 错在哪里？
- 是哪个 domain 对最容易混？
- 是 direct case 错，还是 context-dependent case 错？
- 是应该 fallback 的没 fallback，还是不该 fallback 的误 fallback？
- 是 top2 里有 gold 但 top1 选错，还是完全没看见 gold？

输入：

```text
data/eval/aligned_router_eval_dev_v1.jsonl
reports/experiments/aligned_router_eval_v1/formal/report.json
reports/experiments/aligned_router_ablation_v1/comparison.csv
reports/experiments/aligned_runtime_retrieval_ablation_v1/tfidf/failure_attribution.jsonl
```

输出：

```text
reports/experiments/optimization/router_failure_analysis_v1/
  router_failure_slices.csv
  router_confusion_matrix.csv
  router_failure_examples.jsonl
  report.md
```

验收：

- failure 总数能和 D01/D02 报告对齐。
- 每个失败 case 必须有一个 primary failure tag。
- 至少输出 domain-pair、case_category、history_dependency、fallback_error 四类切片。
- 不能改 router 逻辑。

### O02：再做 router 输入构造消融

要比较的不是 router backend，而是“router 看什么文本”：

| Variant | 输入 |
| --- | --- |
| `current_runtime_input` | 当前 runtime 行为：`query + full dialog_history` |
| `query_only` | 只看当前 query |
| `last_user_plus_query` | 上一个用户问题 + 当前 query |
| `recent_2_turns_plus_query` | 最近 2 轮对话 + 当前 query |
| `recent_4_messages_plus_query` | 最近 4 条 message + 当前 query |
| `rule_resolved_query` | 规则补全后的 query |

核心判断：

- history 能不能提高 `context_domain_accuracy`？
- history 会不会伤害 `direct_single_domain`？
- history 会不会让 fallback 更差？

验收门槛：

- `aligned_domain_accuracy` 不低于 baseline。
- `context_domain_accuracy` 有明确提升，目标至少 `+0.05`。
- `aligned_cross_domain_misroute_rate` 不能比 baseline 高 `0.02` 以上。
- 如果没有 variant 同时满足这些条件，保留 `current_runtime_input` 当前 router 输入。

### O03：最后调 keyword/profile/threshold

在 O01/O02 知道错误类型后，再做定向规则：

- domain alias
- negative keyword
- profile text augmentation
- keyword weight
- router confidence threshold
- fallback / clarify threshold

不要提前靠直觉堆规则。每条规则都必须能追溯到 O01 failure slice。

验收目标：

| Metric | Baseline | Target |
| --- | ---: | ---: |
| `aligned_domain_accuracy` | `0.813725` | `>= 0.850000` |
| `aligned_cross_domain_misroute_rate` | `0.156863` | `<= 0.120000` |
| `aligned_top2_recall` | `0.931373` | `>= 0.940000` |
| D02 TF-IDF routed hit@20 | `0.530854` | higher than baseline |

这些是优化目标，不是必须一次全部达成。没有达成时也要输出失败原因。

## 5. Retrieval 五步

### O04：先切 route-correct retriever miss

只看 router 已经正确时 retriever 仍然失败的 case。

重点样本：

- `route_correct == true`
- `routed_hit_at_20 == false`
- `oracle_domain_hit_at_20 == false`

当前 TF-IDF 下这类 retriever miss 是 `297` 条。

要分清：

- query 和 gold span 词面不重合
- query 需要 history 补全
- chunk search_text 缺少 title / section
- gold span 在 chunk 中但 rank 太靠后
- BM25 / TF-IDF / hybrid 谁能救谁
- dense 是否稳定失败

输出：

```text
reports/experiments/optimization/retrieval_failure_analysis_v1/
  retrieval_failure_slices.csv
  retrieval_variant_win_loss.csv
  retrieval_hard_cases.jsonl
  report.md
```

允许创建：

```text
data/eval/retrieval_hard_regression_candidate_v1.jsonl
```

但这个文件只能是从已有 Doc2Dial gold case 派生的 candidate subset，不能重新标注，不能训练，不能当 hidden。

### O05：再做 retrieval query 构造消融

Router 看什么文本，和 retriever 看什么文本不能混为一谈。O02 解决“进哪个 domain”，O05 解决“进对 domain 后，用什么 query 去找证据”。

候选输入：

| Variant | 输入 |
| --- | --- |
| `current_query_only` | 当前用户 query |
| `rewritten_query` | 当前 runtime rewrite 后 query |
| `last_user_plus_query` | 上一个用户问题 + 当前 query |
| `recent_2_turns_plus_query` | 最近 2 轮 + 当前 query |
| `rule_resolved_retrieval_query` | 针对检索补全实体/主题后的 query |

验收门槛：

- 只在 oracle-domain retrieval 上先比较，避免 router 噪声。
- `oracle_span_hit_at_20` 必须高于 baseline `0.676247` 才能进入 routed runtime 复测。
- `history_unneeded` / direct cases 不能因为拼历史而明显下降。
- 如果 history-aware query 只提升 context-dependent case，但伤害 direct case，需要做 gate，而不是全局替换。

### O06：再做 search_text 字段构造消融

成熟检索优化通常先改可解释的索引文本，而不是先上更复杂模型。

候选改法：

| Variant | 改动 |
| --- | --- |
| `baseline_search_text` | 当前 search_text |
| `title_heading_augmented` | search_text 加 title / section heading |
| `neighbor_heading_augmented` | 加 previous / next section heading |
| `metadata_augmented` | 加 doc_id、domain alias、section metadata |
| `field_weighted_title` | title / heading 作为单独 field 或重复加权 |

先跑 oracle retrieval，再跑 routed runtime retrieval。

验收门槛：

- `oracle_span_hit_at_20` 明显高于 `0.676247`，目标 `>= 0.750000`。
- `gold_chunk_coverage_rate` 不能下降。
- `empty_result_rate` 不能上升。
- p95 latency 不能不可接受地增加。
- 如果只提高 oracle、不提高 routed，要回到 router / rewrite 归因。

### O07：再做 chunk / index / candidate depth 消融

O07 解决“gold span 是否能进入候选池”。这一步仍然属于召回优化。

候选改法：

| Variant | 改动 |
| --- | --- |
| `chunk_current` | 当前 chunk |
| `chunk_small_overlap` | 更小 chunk + overlap |
| `chunk_section_medium` | section-level medium chunk |
| `tfidf_top20` | 当前 TF-IDF top20 |
| `tfidf_top50` | TF-IDF candidate depth 50 |
| `tfidf_top100` | TF-IDF candidate depth 100 |
| `bm25_tuned` | BM25 tokenizer / k1 / b / field boost 诊断 |
| `hybrid_candidate_pool` | sparse + dense 候选池 union，不先做 rerank 结论 |

验收门槛：

- 首要看 candidate recall，不先看 final rank。
- `gold_chunk_coverage_rate` 不能下降。
- 若 top50/top100 明显高于 top20，说明候选深度不足，可以进入 O08 rerank gate。
- 若 chunk 改法提高 recall 但导致 latency 或重复 chunk 过多，需要在 report 中标注 tradeoff。

### O08：最后做 hybrid / reranker / final routed gate

reranker 不能解决“gold 不在候选集”的问题，所以必须放在 O07 之后。

要分两层看：

1. Candidate recall：
   - top20
   - top50
   - top100
   - dense_candidate_k
   - bm25_candidate_k

2. Rerank quality：
   - gold 已经在 candidate 内时，reranker 是否把它排得更靠前？
   - top1 / MRR 是否提高？
   - hit@20 是否被 reranker 误伤？
   - CPU latency 是否可接受？

验收门槛：

- reranker 只能声明改善排序，不能声明改善召回，除非候选召回也同步提高。
- 若 reranker 提高 MRR 但降低 hit@20，不能作为默认方案。
- 若 latency 成本过高，只能作为 optional / local_full 配置。
- 最终必须用 selected router + selected retriever 重新跑 D02 routed runtime retrieval，而不是只报告 oracle retrieval。

## 6. 最终验收

本优化层结束时，必须输出：

```text
reports/experiments/optimization/final_router_retrieval_v1/report.json
reports/experiments/optimization/final_router_retrieval_v1/comparison.csv
reports/experiments/optimization/final_router_retrieval_ingestion_manifest_v1.yaml
```

最终报告至少包含：

- baseline router + baseline retriever
- optimized router + baseline retriever
- baseline router + optimized retriever
- optimized router + optimized retriever

这样才能解释：

- router 优化贡献多少
- retriever 优化贡献多少
- 两者组合后真实 routed hit@20 是否提升

## 7. 当前禁止事项

当前这个文档生成阶段不能：

- 修改 runtime code
- 修改 eval runner
- 修改 config
- 创建数据集
- 跑正式新实验
- 改 G05 主 scorecard

下一步如果进入 O01，实现也应先做只读分析，不直接改 router。
