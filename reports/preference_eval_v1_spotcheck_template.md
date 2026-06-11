# Preference Eval v1 人工 Spot-Check 模板

这份模板固定抽取 `20` 条样本，用于人工复核自动 judge 是否和人类偏好一致。

使用方法：

1. 逐条查看 `reports/preference_eval_round4_vs_dpo_details.jsonl`
2. 人工判断 `left / right` 哪个更好
3. 填写 `人工 winner`、`是否同意自动 judge`、`备注`

## 固定抽检样本

| id | scenario_type | user_query | 人工 winner | 是否同意自动 judge | 备注 |
| --- | --- | --- | --- | --- | --- |
| pref_eval_v1_grounded_001 | groundedness | 如果我是DACA身份，那联邦资助还能不能申？ |  |  |  |
| pref_eval_v1_grounded_002 | groundedness | 家长PLUS额度怎么算？ |  |  |  |
| pref_eval_v1_grounded_003 | groundedness | TPD后续要做什么？ |  |  |  |
| pref_eval_v1_grounded_004 | groundedness | 是不是一定开学后才发钱？ |  |  |  |
| pref_eval_v1_grounded_005 | groundedness | 17,500美元那档对应什么老师？ |  |  |  |
| pref_eval_v1_grounded_006 | groundedness | 这里的‘我们’是谁？ |  |  |  |
| pref_eval_v1_grounded_007 | groundedness | 联系贷款服务机构后通常会聊什么？ |  |  |  |
| pref_eval_v1_grounded_008 | groundedness | 联邦不行的话是不是就都不行？ |  |  |  |
| pref_eval_v1_grounded_009 | groundedness | 家长PLUS基本条件是什么？ |  |  |  |
| pref_eval_v1_grounded_010 | groundedness | 按收入还款先看什么？ |  |  |  |
| pref_eval_v1_clarify_001 | clarification_precision | 那我符合TPD条件吗？ |  |  |  |
| pref_eval_v1_clarify_002 | clarification_precision | 那我现在能不能申请家长PLUS？ |  |  |  |
| pref_eval_v1_clarify_003 | clarification_precision | 那我到底该选哪种按收入还款计划？ |  |  |  |
| pref_eval_v1_clarify_004 | clarification_precision | 那我一定是17,500美元那档吗？ |  |  |  |
| pref_eval_v1_clarify_005 | clarification_precision | 那我是不是开学前就能拿到？ |  |  |  |
| pref_eval_v1_clarify_006 | clarification_precision | 那我接下来先看哪一种资助？ |  |  |  |
| pref_eval_v1_clarify_007 | clarification_precision | 我到底该选延期还是宽限期？ |  |  |  |
| pref_eval_v1_clarify_008 | clarification_precision | 那我现在最多能借多少？ |  |  |  |
| pref_eval_v1_clarify_009 | clarification_precision | 那我现在具体怎么交？ |  |  |  |
| pref_eval_v1_clarify_010 | clarification_precision | 我是继父，那我一定可以申请吗？ |  |  |  |

## 当前自动结果

- 自动评测文件：
  - [pairwise 详情](</C:/Users/haolin6/Desktop/new project/reports/preference_eval_round4_vs_dpo_details.jsonl>)
  - [gold judge 对齐](</C:/Users/haolin6/Desktop/new project/reports/preference_eval_gold_judge_v1.jsonl>)
  - [metrics](</C:/Users/haolin6/Desktop/new project/reports/preference_eval_round4_vs_dpo_metrics.json>)

- 当前自动指标：
  - `pairwise_win_rate_vs_prev = 0.9000`
  - `human_agreement_with_judge = 1.0000`

注意：

- 当前 `human_agreement_with_judge` 来自启发式 judge，不等于真实人工结论。
- 这份 spot-check 模板的作用，就是后续用人工复核去校正这个数字是否可信。
