# Domain Router 评测集字段说明

这份评测集用于验证四域 `domain router` 的第一版效果，重点是判断：

- 问题是否应该进入某个公共服务 domain
- 如果应该进入，应该进入哪个 domain
- 如果领域边界不清，是否应低置信度回退到澄清

## Case 字段

- `id`
  - 样本唯一标识
- `query`
  - 当前轮用户问题
- `dialog_history`
  - 可选历史上下文
- `expected_domain`
  - 预期主 domain；若应回退澄清则为空字符串
- `should_abstain`
  - 是否应该因为低置信度而回退到 fallback / clarification

## Prediction 字段

`src/runtime/cli.py eval-router` 产出的预测 JSONL 至少包含：

- `id`
- `predicted_domain`
- `predicted_confidence`
- `predicted_top2_domains`
- `reason`

## 指标

- `domain_accuracy`
  - 非 abstain 样本里，主 domain 是否命中
- `top2_recall`
  - 非 abstain 样本里，预期 domain 是否进入 top-2
- `low_confidence_abstain_rate`
  - 应回退样本里，是否成功低置信度回退
- `cross_domain_misroute_rate`
  - 非 abstain 样本里，被路由到错误 domain 的比例
