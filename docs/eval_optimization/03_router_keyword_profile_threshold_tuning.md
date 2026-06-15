# O03 Router Keyword/Profile/Threshold Tuning

```yaml
stage_id: O03_router_keyword_profile_threshold_tuning
area: router
objective: tune keyword/profile/threshold behavior using O01/O02 evidence
depends_on:
  - O01_router_failure_analysis
  - O02_router_input_resolution_ablation
```

## 目标

O03 才允许提出 router 逻辑或配置变更，但必须是 evidence-driven。

可优化范围：

- domain keyword / alias
- negative keyword
- domain profile text
- keyword boost weight
- router confidence threshold
- fallback / clarify threshold

不可做：

- 不上 LLM router。
- 不修改 generation。
- 不修改 retriever。
- 不用 test set 反复人工调到过拟合。

## 输入

```text
reports/experiments/optimization/router_failure_analysis_v1/report.md
reports/experiments/optimization/router_input_ablation_v1/report.json
reports/experiments/optimization/router_input_ablation_v1/history_helpful_cases.jsonl
reports/experiments/optimization/router_input_ablation_v1/history_harmful_cases.jsonl
configs/domains_doc2dial_runtime/*.yaml
src/runtime/router.py
```

## 调优候选

| Candidate | 何时使用 |
| --- | --- |
| `alias_expansion` | O01 显示某 domain 关键词覆盖不足 |
| `negative_keyword_rules` | 高频误路由来自干扰词 |
| `profile_text_augmentation` | top2 都不含 gold domain |
| `keyword_weight_tuning` | gold 常在 top2 但 top1 错 |
| `confidence_threshold_tuning` | fallback false positive / false negative 明显 |
| `input_variant_gate` | O02 显示 history 对部分 case 有帮助但全局有伤害 |

## 执行步骤

1. 从 O01 failure slices 选 top 3 问题。
2. 每个问题写一条 hypothesis：
   - 失败现象
   - 可能原因
   - 拟修改点
   - 预期改善 metric
   - 可能副作用
3. 先实现 non-default candidate config 或 candidate code path。
4. 跑 D01 router dev。
5. 跑 D02 fixed-retriever routed runtime retrieval，确认 router 改动是否转化为 retrieval 提升。
6. 输出 aggregate report。

## 输出

```text
reports/experiments/optimization/router_tuning_v1/
  comparison.csv
  selected_router_candidate.yaml
  regression_cases.jsonl
  report.json
  manifest.json
```

如果创建 regression candidate：

```text
data/eval/router_boundary_regression_candidate_v1.jsonl
```

要求：

- 只能来自 O01/O02 失败 case 或 rubric-first boundary case。
- 必须记录 `source_case_id` 或 rubric。
- 不能进入 training。
- 不能命名为 hidden。

## 验收标准

优先目标：

| Metric | Baseline | Target |
| --- | ---: | ---: |
| `aligned_domain_accuracy` | `0.813725` | `>= 0.850000` |
| `aligned_cross_domain_misroute_rate` | `0.156863` | `<= 0.120000` |
| `aligned_top2_recall` | `0.931373` | `>= 0.940000` |
| D02 TF-IDF routed hit@20 | `0.530854` | improve |

最低接受条件：

- overall router accuracy 不下降。
- cross-domain misroute 不上升。
- D02 routed hit@20 不下降。
- failure slice report 能解释没达到 target 的原因。

## 不能碰

- 不能把 candidate 直接写入 `configs/runtime/default.yaml`。
- 不能让 router 优化改变 retriever variant。
- 不能用 D03 generation 指标证明 router 变好。
- 不能把 boundary candidate 当 hidden。

## 进入下一步的条件

O03 完成后必须确定：

```yaml
selected_router_candidate:
selected_router_input_variant:
selected_router_backend:
selected_router_config_path:
router_metrics:
routed_retrieval_impact:
```
