# Tool Router SFT v2 实验报告

## 1. 实验目的

这轮实验的目标不是重新证明 router 能训练，而是验证：

**在已经有 `tool_router_sft_v1` 的基础上，补一批更针对 clarification / no-tool 边界的样本，能不能把 router 的关键指标继续往前推。**

重点修的边界是：

- clarification boundary
- no-tool explanation vs `retrieve_policy`
- personal status vs generic policy

## 2. 训练设置

- base model: `Qwen3-4B-Instruct-2507`
- dataset: `tool_decision_train_v2_router_messages`
- train samples: `120`
- finetuning type: `lora`
- lora rank: `8`
- lora alpha: `16`
- lora target: `all`
- learning rate: `1e-4`
- epochs: `3`
- train config: [qwen3_tool_router_sft_v2.yaml](</C:/Users/haolin6/Desktop/new project/configs/llamafactory/qwen3_tool_router_sft_v2.yaml>)
- output dir: [tool-router-sft-v2](</C:/Users/haolin6/Desktop/new project/saves/qwen3-4b/tool-router-sft-v2>)

## 3. 训练结果

- `train_loss = 0.9928`
- `eval_loss = 0.0467`
- `train_runtime = 95.39s`

结论：

- 训练链路稳定。
- 数据格式、LoRA 配置和训练入口都没有问题。

## 4. 对照对象

这轮对比固定用了 4 个对象：

- `prompt_only_base`
- `rule_router_v1`
- `tool_router_sft_v1`
- `tool_router_sft_v2`

评测集分两层：

- `tool_decision_heldout_v2 = 48`
- `tool_decision_challenge_v1 = 24`

## 5. heldout v2 结果

| system | tool_decision_accuracy | tool_selection_accuracy | clarification_accuracy | action_accuracy | unnecessary_tool_call_rate | wrong_tool_rate |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| prompt_only_base | 0.9792 | 1.0000 | 0.6667 | 0.9792 | 0.0625 | 0.0000 |
| rule_router_v1 | 0.6667 | 0.4688 | 0.6667 | 0.3125 | 1.0000 | 0.5312 |
| tool_router_sft_v1 | 0.9792 | 0.9062 | 0.6667 | 0.9167 | 0.0625 | 0.0938 |
| tool_router_sft_v2 | 0.9792 | 0.9688 | 0.6667 | 0.9583 | 0.0625 | 0.0312 |

heldout v2 上最关键的变化：

- 相比 `tool_router_sft_v1`
  - `action_accuracy`: `0.9167 -> 0.9583`
  - `wrong_tool_rate`: `0.0938 -> 0.0312`
- 相比 `prompt_only_base`
  - `tool_selection_accuracy` 仍略弱
  - `clarification_accuracy` 没有改善

## 6. challenge v1 结果

| system | tool_decision_accuracy | tool_selection_accuracy | clarification_accuracy | action_accuracy | unnecessary_tool_call_rate | wrong_tool_rate |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| prompt_only_base | 0.7917 | 0.7333 | 0.7917 | 0.7917 | 0.1111 | 0.0000 |
| rule_router_v1 | 0.6250 | 0.5333 | 0.7083 | 0.3333 | 1.0000 | 0.4667 |
| tool_router_sft_v1 | 0.9583 | 0.9333 | 0.7083 | 0.9167 | 0.1111 | 0.0667 |
| tool_router_sft_v2 | 0.9167 | 1.0000 | 0.7500 | 0.9167 | 0.2222 | 0.0000 |

challenge v1 上最关键的变化：

- 相比 `tool_router_sft_v1`
  - `clarification_accuracy`: `0.7083 -> 0.7500`
  - `wrong_tool_rate`: `0.0667 -> 0.0000`
  - 但 `tool_decision_accuracy` 从 `0.9583` 回落到 `0.9167`
  - `unnecessary_tool_call_rate` 从 `0.1111` 升到 `0.2222`

## 7. 结论

这轮 v2 不是失败，但也不是“可以直接进 RL”的版本。

可以明确确认的正向点：

- `tool_router_sft_v2` 相比 v1 确实学到了一部分更干净的动作选择边界
- 它把 `action_accuracy` 和 `wrong_tool_rate` 推进了一步
- 说明新增的 v2 booster 方向是有效的

仍然没过 gate 的地方：

- `clarification_accuracy` 在 heldout 上只有 `0.6667`
- 按当前门槛，进入下一步至少需要 `clarification_accuracy >= 0.85`
- challenge 上 `unnecessary_tool_call_rate` 还出现了副作用上升

一句话结论：

**`tool_router_sft_v2` 证明了“专门补 router 边界样本”是有效的，但它仍然没有把 clarification 做到足够稳，因此当前不应该继续进入 tool 轻量 RL。**

## 8. 相关文件

- heldout 评测：
  - [v2 预测](</C:/Users/haolin6/Desktop/new project/reports/tool_decision_prompt_tool_router_sft_v2_heldout_v2_predictions.jsonl>)
  - [v2 指标](</C:/Users/haolin6/Desktop/new project/reports/tool_decision_prompt_tool_router_sft_v2_heldout_v2_eval.csv>)
- challenge 评测：
  - [v2 预测](</C:/Users/haolin6/Desktop/new project/reports/tool_decision_prompt_tool_router_sft_v2_challenge_v1_predictions.jsonl>)
  - [v2 指标](</C:/Users/haolin6/Desktop/new project/reports/tool_decision_prompt_tool_router_sft_v2_challenge_v1_eval.csv>)
- scorecard：
  - [alignment scorecard](</C:/Users/haolin6/Desktop/new project/reports/alignment_scorecard_current_system_v2.md>)
