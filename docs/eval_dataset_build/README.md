# Eval Dataset Build Layer

这个目录是 G01-G07 之后的下一阶段：正式测试集构建与 runner 接入设计。

它不是 `docs/eval_goals/` 的替代，而是后续执行层。前一阶段已经解决了 eval 体系、aligned runtime、contract、scorecard 和 badcase workflow；本阶段专门解决：

- aligned router eval 测试集怎么构建
- routed runtime retrieval scorecard 怎么接入已有 Doc2Dial gold hit 逻辑
- failure attribution report 怎么归因
- oracle-evidence generation eval 怎么从 `studentaid` 单域扩展到四域
- runner adapter 和统一 report 输出怎么接入 G05 scorecard

## 执行入口

继续本阶段时优先读取：

1. `docs/eval_dataset_build/dataset_build_state.yaml`
2. `docs/eval_dataset_build/00_dataset_build_protocol.md`
3. `docs/eval_dataset_build/04_runner_adapter_and_report_output.md`
4. 当前 `current_stage` 对应的小阶段文档
5. 小阶段文档中列出的必读文件

不要默认创建数据集。只有当前阶段文档的 acceptance criteria 允许创建 `data/eval/*.jsonl` 时，才可以写入数据文件。

## 恢复提示词

以后可以这样启动下一阶段：

```text
按 docs/eval_dataset_build/dataset_build_state.yaml 的 current_stage 继续执行。
先读取 dataset_build_state.yaml、00_dataset_build_protocol.md、04_runner_adapter_and_report_output.md、当前 stage 文档，以及当前 stage 文档列出的 source files。
不要创建 hidden set，不要把测试集结果直接写入 G05；正式结果必须经过 eval_report_v1。
不要推进到下一个 stage，除非当前 stage 的 acceptance criteria 全部满足并已更新 state。
```

## 文档索引

| Order | Stage ID | Document | Purpose |
| --- | --- | --- | --- |
| 0 | protocol | `00_dataset_build_protocol.md` | 规定本阶段如何续跑、验收、更新状态 |
| 1 | `D01_aligned_router_eval_dataset` | `01_aligned_router_eval_dataset.md` | 构建 aligned router eval 的三类样本设计和比例约束 |
| 2 | `D02_routed_runtime_retrieval_scorecards` | `02_routed_runtime_retrieval_scorecards.md` | 定义 Oracle Retrieval、Routed Runtime Retrieval、Failure Attribution 三张表 |
| 3 | `D03_oracle_generation_4domain_dataset` | `03_oracle_generation_4domain_dataset.md` | 把现有 `studentaid` oracle-evidence generation eval 扩展到四域 |
| 4 | `D04_runner_adapter_and_report_output` | `04_runner_adapter_and_report_output.md` | 定义 runner schema adapter、统一 report 输出和 G05 scorecard ingestion 规则 |

## 当前硬边界

- 当前 aligned domain set 是 `dmv / ssa / studentaid / va`。
- 当前阶段不做 review-loop challenge set 和 safety set；它们后续单独做。
- Router 数据集可以包含 Codex-authored boundary cases，但必须先写 rubric，再生成 case。
- Retrieval 正式分数必须复用 `doc_id + span_ids overlap` 的 strict hit 逻辑。
- Generation eval 必须固定正确 evidence，隔离 retrieval 影响，再比较 base / SFT / DPO。
- 测试集结果不能直接进入 G05；必须经过 runner adapter、score、`eval_report_v1`，再进入 scorecard ingestion。
- 不同节点的 details 可以不同，但 report 外壳和 metric row 字段必须统一。
- 不创建 hidden set。
- 不把任何 heldout/hidden failure 直接回流训练。
- 不把 legacy `irs/medicare` 结果混入 aligned scorecard。
