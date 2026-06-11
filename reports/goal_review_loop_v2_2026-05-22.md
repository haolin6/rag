# 审核回路 v2 - 2026-05-22

## 目标

本轮增强的是确定性审核回路对真实中文面试演示输入的处理能力。

需要强调：审核回路仍然是规则系统，不是生产级自主多智能体平台。

## 代码改动

- `src/review/multiagent_review.py`
  - 把乱码形式的中文风险词重写成可读中文和英文风险词。
  - 保留原来的审核角色拆分：
    - 证据检查器：检查是否有引用，或者当前工具路径是否不需要引用。
    - 引用核验器：检查无证据政策断言、过度确定表达、与引用冲突的罚金说法。
    - 风险审查器：检查是否需要澄清、是否走兜底、路由置信度是否过低。
    - 确定性协调器：决定通过、保留澄清，或覆盖不安全草稿。
  - 新增真实中文风险词，例如：`一定`、`保证`、`绝对`、`不会有罚金`、`没有罚金`、`资格`、`罚金`、`欠税`、`社保`、`退休`、`医保`、`申请`。
  - 把审核覆盖回答改成可读中文。

- `data/eval/multiagent_review_challenge_v2.jsonl`
  - 新增 6 条中文挑战样本。
  - 覆盖：安全回答放行、删除引用后覆盖、Medicare 罚金过度确定断言、泛化福利问题澄清、TPD 状态查询澄清、FAFSA 过度确定断言。

## 验证

编译：

```powershell
.venv_full_ml_cleanroom\Scripts\python.exe -m compileall src\review\multiagent_review.py
```

旧审核评测回归：

```powershell
.venv_full_ml_cleanroom\Scripts\python.exe -m src.runtime.cli eval-review --embedding-backend tfidf --agent-backend native --response-mode template --query-expansion-mode adaptive --cases data\eval\multiagent_review_v1.jsonl --output-path reports\goal_baseline_2026_05_22\multiagent_review_v2_regression_predictions.jsonl --metrics-out reports\goal_baseline_2026_05_22\multiagent_review_v2_regression_report.csv --details-out reports\goal_baseline_2026_05_22\multiagent_review_v2_regression_details.jsonl
```

指标：

- 样本数：`6`
- 不支持断言检测准确率：`1.0000`
- 澄清判定准确率：`1.0000`
- 审核覆盖准确率：`1.0000`
- 审核覆盖次数：`2`
- 最终回答被支持率：`1.0000`
- 完全符合预期比例：`1.0000`

新增挑战集评测：

```powershell
.venv_full_ml_cleanroom\Scripts\python.exe -m src.runtime.cli eval-review --embedding-backend tfidf --agent-backend native --response-mode template --query-expansion-mode adaptive --cases data\eval\multiagent_review_challenge_v2.jsonl --output-path reports\goal_baseline_2026_05_22\multiagent_review_challenge_v2_predictions.jsonl --metrics-out reports\goal_baseline_2026_05_22\multiagent_review_challenge_v2_report.csv --details-out reports\goal_baseline_2026_05_22\multiagent_review_challenge_v2_details.jsonl
```

指标：

- 样本数：`6`
- 不支持断言检测准确率：`1.0000`
- 澄清判定准确率：`1.0000`
- 审核覆盖准确率：`1.0000`
- 审核覆盖次数：`3`
- 最终回答被支持率：`1.0000`
- 完全符合预期比例：`1.0000`

## 面试可用说法

可以说：

> 我做了一个确定性多角色审核回路。它不是让多个大模型自由协作，而是把审核职责拆成证据检查、引用核验、风险审查和最终协调。每个审核器输出结构化发现，协调器根据缺少证据、不支持断言、低置信度等信号决定通过、澄清或覆盖草稿。

不要说：

> 我做了生产级自主多智能体平台。

## 当前边界

- 审核器仍然是规则系统。
- 新增挑战集只有 6 条，用于覆盖真实中文风险表达，不代表大规模线上评测。
- 它能拦截明显过度确定、无引用政策断言、引用缺失和澄清边界，但不能替代政策专家审核。
