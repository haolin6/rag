# Tool Router SFT v1 实验报告

## 1. 实验目的

这轮实验的目标是把 `tool / no-tool` 从“只有规则 baseline 和 prompt baseline”推进到第一版真正训练出来的 LoRA router。

核心问题是：
**专门做一轮 router SFT，能不能把当前 tool 路由边界从 `prompt_only_round4_sft` 再往前推一步。**

## 2. 训练设置

- base model: `Qwen3-4B-Instruct-2507`
- dataset: `tool_decision_train_v1_router_messages`
- train samples: `96`
- validation split: `0.1`
- finetuning type: `lora`
- lora rank: `8`
- lora alpha: `16`
- learning rate: `1e-4`
- epochs: `3`
- train config: `configs/llamafactory/qwen3_tool_router_sft_v1.yaml`

## 3. 训练结果

输出目录：
- `saves/qwen3-4b/tool-router-sft-v1`

核心训练指标：
- `train_loss = 1.2084`
- `eval_loss = 0.0732`
- `epoch = 3.0`
- `train_runtime = 73.29s`

这说明训练链路本身是正常收敛的，不是格式错误或训练没起作用。

## 4. v1 路由评测结果

评测集：
- `data/eval/tool_decision_eval_v1.jsonl`
- `24` 条 case

评测输出：
- `reports/tool_decision_prompt_tool_router_sft_v1_predictions.jsonl`
- `reports/tool_decision_prompt_tool_router_sft_v1_eval.csv`
- `reports/tool_decision_prompt_tool_router_sft_v1_details.jsonl`

核心指标：
- `tool_decision_accuracy = 0.9167`
- `tool_selection_accuracy = 0.8750`
- `clarification_accuracy = 0.8333`
- `action_accuracy = 0.8333`
- `unnecessary_tool_call_rate = 0.2500`
- `wrong_tool_rate = 0.1250`

## 5. 最关键的发现

这轮 `tool_router_sft_v1` 在当前 `tool_decision_eval_v1` 上，没有把路由边界继续往前推。

更具体地说：
- 它和 `prompt_only_round4_sft` 的核心指标完全一样。
- 逐题对比后，`24` 条预测里变化数是 `0`。

也就是说，在这套 v1 路由评测上：
**当前训练出来的 router 行为，与之前的 `round4 SFT` prompt router 完全一致。**

## 6. 这说明了什么

这轮结果说明 3 件事：

1. `tool_decision_train_v1` 不是空转。
   - LoRA 训练和加载都成功，说明数据格式、训练配置、推理链路都通了。

2. 当前 v1 路由评测集不足以把这轮 router 和已有 prompt router 拉开差距。
   - 它更像是固定回归集，而不是强区分 challenge 集。

3. 当前训练样本还没有真正修到最关键的边界。
   - 仍然卡在：
     - 缺编号/账号时忘记先澄清
     - 把“解释已有内容”误判成 `retrieve_policy`
     - 把个性化状态问题泛化成一般政策检索

## 7. 下一步建议

当前最合理的下一步不是直接进 `GRPO / RLOO`，而是：

1. 先补 `tool_decision_heldout_v2` 和 `tool_decision_challenge_v1`
   - 让 router 有更强区分性的评测
2. 再补一批更针对边界错误的 router train data
   - 尤其是 clarification boundary
   - no-tool explanation vs retrieve_policy
   - personal status vs generic policy
3. 再跑 `tool_router_sft_v2`
   - 看是否终于能和 `prompt_only_round4_sft` 拉开差距

一句话总结：
**这轮 `tool_router_sft_v1` 证明了专用 router 训练链路已经跑通，但还没有在当前 v1 路由评测上超过已有 prompt router 基线。**
