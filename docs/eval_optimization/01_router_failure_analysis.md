# O01 Router Failure Analysis

```yaml
stage_id: O01_router_failure_analysis
area: router
objective: identify where and why the fixed keyword_tfidf router fails before changing router logic
depends_on:
  - docs/eval_dataset_build/01_aligned_router_eval_dataset.md
  - docs/eval_dataset_build/02_routed_runtime_retrieval_scorecards.md
  - reports/experiments/aligned_router_ablation_v1/comparison.csv
  - reports/experiments/aligned_runtime_retrieval_ablation_v1/comparison.csv
```

## 目标

O01 不优化 router，只解释 router 失败。

当前已知 baseline：

| Metric | Value |
| --- | ---: |
| `keyword_tfidf.aligned_domain_accuracy` | `0.813725` |
| `keyword_tfidf.aligned_top2_recall` | `0.931373` |
| `keyword_tfidf.aligned_cross_domain_misroute_rate` | `0.156863` |
| D02 fixed-router `route_accuracy` | `0.781910` |

O01 要回答：

- 哪些 gold domain 最容易被路由错？
- 错到哪个 predicted domain？
- 错误主要来自 direct、context-dependent，还是 boundary/fallback？
- gold domain 是否进入 top2？如果进入 top2，说明排序/threshold 问题；如果没进入，说明 profile/keyword 覆盖问题。
- D02 routed retrieval 中的 router failure 是否和 D01 router eval 的失败类型一致？

## Source Files

必读：

```text
data/eval/aligned_router_eval_dev_v1.jsonl
reports/experiments/aligned_router_eval_v1/formal/report.json
reports/experiments/aligned_router_ablation_v1/comparison.csv
reports/experiments/aligned_runtime_retrieval_ablation_v1/tfidf/failure_attribution.jsonl
configs/runtime/doc2dial_aligned.yaml
src/runtime/router.py
```

只在需要字段定义时读取：

```text
src/eval/aligned_router_eval_runner.py
src/eval/aligned_runtime_retrieval_runner.py
docs/eval_dataset_build/04_runner_adapter_and_report_output.md
```

## 分析切片

必须输出这些 slice：

| Slice | Purpose |
| --- | --- |
| `gold_domain -> predicted_domain` | 找 domain confusion |
| `case_category` | direct / context / boundary 哪类更差 |
| `construction_method` | dataset-derived vs rubric-authored 是否不同 |
| `route_mode` | single-domain vs fallback/clarify |
| `top2_contains_gold` | 判断是 candidate 缺失还是排序错误 |
| `fallback_error_type` | false fallback / missed fallback / wrong single domain |
| `runtime_router_failure_overlap` | D02 retrieval failure 中 router 层占比 |

## 执行步骤

1. 读取 D01 router dev predictions/details。
2. 标准化每条 case：
   - `case_id`
   - `gold_domain`
   - `predicted_domain`
   - `route_correct`
   - `case_category`
   - `should_fallback`
   - `top2_domains`
   - `top2_contains_gold`
3. 生成 confusion matrix。
4. 生成 failure slice table。
5. 从每个高频 slice 抽样失败例子。
6. 对照 D02 `failure_attribution.jsonl` 中 `primary_failure_layer == router` 的 case，确认真实 runtime 中 router failure 的占比和类型。
7. 写出人可读 `report.md`，给 O02/O03 提供优化假设。

## 输出

```text
reports/experiments/optimization/router_failure_analysis_v1/
  router_confusion_matrix.csv
  router_failure_slices.csv
  router_failure_examples.jsonl
  runtime_router_failure_overlap.csv
  report.md
```

## 验收标准

- failure case 数能和 D01 formal report 对齐。
- D02 TF-IDF `router` failure 数能和 `failure_attribution.jsonl` 对齐。
- 每个失败 case 至少有一个 `failure_tag`。
- `report.md` 必须给出 O02/O03 的具体假设，而不是只说“router 需要优化”。
- 不要求指标提升，因为本阶段不改逻辑。

## 不能碰

- 不能修改 `src/runtime/router.py`。
- 不能修改 `configs/runtime/*.yaml`。
- 不能创建训练数据。
- 不能把失败 case 直接写入 hidden set。
- 不能把 generation answer correctness 混入 router 分析。

## 进入下一步的条件

完成 O01 后，必须能明确回答：

```text
router 优化应该优先解决 history 输入问题，还是 keyword/profile/threshold 问题？
```

如果 history/context 类失败占主要部分，先进入 O02。
如果 keyword/profile 类失败明显，O02 仍需做最小输入消融，然后 O03 再调规则。
