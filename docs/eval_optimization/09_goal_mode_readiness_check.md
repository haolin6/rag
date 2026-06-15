# Goal Mode Readiness Check

```yaml
doc_id: goal_mode_readiness_check_v1
date: 2026-06-15
scope: verify whether Codex can execute O01-O08 across context compaction
status: ready_with_stage_implementation_tests_required
```

## 总结结论

Codex 可以按当前总 spec 进入 goal 模式逐步优化路由和召回，但要按严格工程循环执行：

```text
read state
-> read protocol/spec/current stage
-> run baseline-aligned diagnostic
-> implement only the current isolated change
-> test
-> write report
-> update state
-> move to next stage
```

当前文档已经提供：

- goal-mode 入口顺序
- baseline metrics
- O01-O08 stage index
- 每阶段输入/输出/验收
- 失败降级策略
- 不允许碰的边界

还没有提供的是实现阶段的实际 runner/tests 文件。它们应在每个 stage 实现时创建，不能在文档阶段提前声明“测试已完成”。

## Goal 模式可执行性检查

| Check | Status | Evidence |
| --- | --- | --- |
| Minimal context entry | Pass | `README.md` and `00_optimization_protocol.md` define read order |
| State tracking | Pass | `optimization_state.yaml` has `current_stage`, `stage_index`, `planned_outputs`, `artifacts`, `next_action` |
| Context compaction recovery | Pass | baseline metrics and constraints are in `optimization_state.yaml` |
| Stage decomposition | Pass | O01-O03 router, O04-O08 retrieval |
| Code boundary | Pass | current pass is doc-only and forbids runtime/config/data changes |
| Failure fallback | Pass after this check | baseline-preserving fallback policy is defined |
| Test completeness | Partial | test requirements are defined; implementation tests still need to be created per stage |

## 失败替代方案矩阵

| Stage | If optimization fails | Fallback |
| --- | --- | --- |
| O01 router failure analysis | slices are inconsistent or source fields missing | stop before tuning, add analyzer field-mapping test, keep `keyword_tfidf` |
| O02 router input ablation | history-aware input does not beat baseline or hurts boundary/direct cases | keep current router input; O03 only tunes keyword/profile/threshold |
| O03 router tuning | no candidate improves D01 and D02 together | keep `keyword_tfidf`; write negative tuning report; proceed to retrieval analysis using fixed baseline router |
| O04 retrieval failure analysis | buckets are ambiguous or counts do not align | do not optimize; add count-alignment test and manually inspect sample buckets |
| O05 retrieval query ablation | history/resolved query does not improve oracle retrieval | keep current retrieval query; proceed to search_text |
| O06 search_text ablation | field augmentation adds noise or does not improve oracle/routed metrics | keep baseline search_text; proceed to chunk/index/candidate depth |
| O07 chunk/index/candidate depth | deeper/chunk variants do not improve or latency/duplicates are too high | keep current TF-IDF top20 candidate path; proceed to O08 only for optional reranker diagnostics |
| O08 hybrid/rerank/final gate | final combination does not beat baseline or latency too high | no default change; keep diagnostic optional profile only if clearly useful |

## 测试完整性矩阵

| Stage | Required tests before claiming stage complete |
| --- | --- |
| O01 | analyzer py_compile; D01 failure count aligns with formal report; D02 router failure count aligns with `failure_attribution.jsonl`; CSV/JSON output schema test |
| O02 | router input builder unit test; per-variant metric row schema test; history_helpful/history_harmful count test; aggregate `eval_report_v1`; scorecard ingestion test |
| O03 | candidate config/code-path unit test; D01 metric regression test; D02 fixed-retriever routed metric regression test; no default config mutation test; scorecard ingestion test |
| O04 | per-case variant win/loss alignment test; bucket assignment coverage test; candidate subset no-hidden/no-training fields test; CSV/JSON output schema test |
| O05 | retrieval query builder unit test; oracle-domain retrieval metric test; direct/context slice regression test; routed follow-up gate test; scorecard ingestion test if formal report emitted |
| O06 | search_text variant builder unit test; forbidden field exclusion test; oracle/routed metric report test; duplicate/noise slice test; scorecard ingestion test |
| O07 | chunk/index variant construction test; candidate depth curve shape test; latency/index-size fields test; hit rule unchanged test; scorecard ingestion test |
| O08 | four-way decomposition test; reranker tradeoff test; final report schema test; scorecard ingestion test; default-vs-optional claim boundary test |

## 当前是否可以直接开始 O01

可以。

O01 是 read-only analysis stage，当前资料足够：

```text
optimization_state.yaml
01_router_failure_analysis.md
data/eval/aligned_router_eval_dev_v1.jsonl
reports/experiments/aligned_router_eval_v1/formal/report.json
reports/experiments/aligned_runtime_retrieval_ablation_v1/tfidf/failure_attribution.jsonl
```

O01 的第一步不应改 router。应先生成 analyzer/report，并补 O01 的输出 schema/count alignment tests。

## 不能宣称的内容

在 O01-O08 真正实现并跑完前，不能宣称：

- router 已经优化成功
- retrieval 已经优化成功
- default runtime 已经升级
- reranker 是默认链路
- new score 已经进入 G05

当前只能说：

```text
已完成 router/retrieval optimization loop 的 goal-mode spec scaffold。
```

## 状态更新要求

每个 stage 完成时，`optimization_state.yaml` 必须记录：

```yaml
artifacts:
  <stage_id>:
    status: completed | completed_no_change | blocked
    report:
    tests:
    selected_candidate:
    fallback_used:
last_verified:
  commands:
  result:
next_action:
```

如果同一个 blocking condition 连续三次阻止前进，才应标记 `blocked`；否则应输出 negative report 并选择 baseline fallback。
