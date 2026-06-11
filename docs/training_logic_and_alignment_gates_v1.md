# 对话智能体训练逻辑与阶段门槛（v1）

## 1. 目标

这份文档把当前项目的训练顺序、阶段门槛、评测分层和 checkpoint 升级规则固定下来。

核心目的只有两个：

1. 不再只凭 `train_loss / eval_loss` 或少量 probe 决定下一步训练。
2. 把 `SFT / DPO / tool training / 轻量 RL` 明确拆成独立能力线。

## 2. 当前固定训练逻辑

### 2.1 回答生成线

- `SFT`
  - 解决“会不会做”
  - 目标：grounded 回答、澄清、基础客服模板、多轮流程
- `Preference Data`
  - 定义“哪个回答更好”
  - 目标：形成 `chosen / rejected`
- `DPO`
  - 解决“会做了，但默认不稳定、不够像目标风格”
  - 目标：让更好的回答更稳定成为默认输出

### 2.2 工具策略线

- `Tool Training`
  - 解决“该不该调工具、调哪个工具、要不要先澄清”
  - 这是单独策略问题，不等于回答生成
- `轻量 RL`
  - 只在 tool router baseline 已成立、奖励信号稳定、剩余问题主要是边界和策略不稳时进入

## 3. 阶段门槛

### 3.1 继续做 SFT

满足任一条件，就继续 SFT：

- `grounded_correct_rate < 0.80`
- `unsupported_claim_rate > 0.12`
- `clarification_appropriateness < 0.75`
- `completion_rate < 0.75`
- `best_of_8_good_rate < 0.70`

### 3.2 从 SFT 进入 DPO

必须同时满足：

- `grounded_correct_rate >= 0.80`
- `unsupported_claim_rate <= 0.12`
- `clarification_appropriateness >= 0.75`
- `completion_rate >= 0.75`
- `best_of_8_good_rate >= 0.70`
- `best_of_8_vs_greedy_gain >= 0.15`
- 最近连续两轮 SFT 在 held-out 上综合提升都 `< 0.02`

### 3.3 DPO 算有效

必须同时满足：

- `pairwise_win_rate_vs_prev >= 0.58`
- `grounded_correct_rate`、`unsupported_claim_rate`、`completion_rate` 任一项不能退化超过 `0.03`
- `human_agreement_with_judge >= 0.80`

### 3.4 进入 tool 专项训练

满足任一条件，就进入 `tool_decision_train_v1`：

- `action_accuracy < 0.90`
- `clarification_accuracy < 0.85`
- 相对 `rule_router_v1` 的 `action_accuracy` 差距 `> 0.05`

### 3.5 进入轻量 RL（tool 线）

必须先具备：

- `tool_decision_train_v1`
- 一个 `LoRA router baseline`

然后同时满足：

- `action_accuracy >= 0.93`
- `clarification_accuracy >= 0.90`
- challenge set 上仍有稳定边界掉点
- `human_agreement_with_judge >= 0.80`

## 4. Scorecard 结构

统一采用 `alignment_scorecard_v1`：

- `checkpoint_name`
- `capability_metrics`
- `preference_metrics`
- `policy_metrics`
- `stability_metrics`
- `promotion_decision`

统一采用 `promotion_gate_v1`：

- `continue_sft`
- `enter_dpo`
- `expand_preference_only`
- `start_tool_training`
- `eligible_for_light_rl`

## 5. 评测栈

### 5.1 分层数据

- `smoke`
  - 每条线 `8-12` 题
  - 只用于快速回归
- `heldout`
  - 回答侧核心集
  - 用于 checkpoint 对比
- `challenge`
  - 更偏边界、对抗、风格、改写
  - 用于判断是否只是记住模板
- `pairwise_eval`
  - 用于偏好对齐评测
- `tool_data`
  - 单独维护 train / heldout / challenge

### 5.2 混合评测原则

默认采用混合评测：

- 规则指标
- held-out 固定题
- challenge 边界题
- pairwise judge
- 少量人工 spot-check

不再只靠：

- 单一 loss
- 4 到 6 道 probe
- 单次主观印象

## 6. 每轮训练后的固定动作

### SFT 后

必须跑：

- `smoke`
- `heldout`
- `challenge`
- `best-of-8` 诊断

### DPO 后

必须跑：

- 相对 SFT baseline 的 pairwise win-rate
- capability 回归检查
- `20-30` 条人工抽检

### tool checkpoint 后

必须同时对比：

- `prompt_only_base`
- `rule_router_v1`
- 上一版 tool model

## 7. 当前项目默认锚点

- 回答生成主基座：
  - `studentaid round4 SFT`
- 偏好增强分支：
  - `round4 SFT + DPO`
- 工具策略基线：
  - `rule_router_v1`
  - `prompt_only_base`

## 8. 参考来源

- InstructGPT: [https://arxiv.org/abs/2203.02155](https://arxiv.org/abs/2203.02155)
- Anthropic RLHF assistant: [https://www.anthropic.com/research/training-a-helpful-and-harmless-assistant-with-reinforcement-learning-from-human-feedback](https://www.anthropic.com/research/training-a-helpful-and-harmless-assistant-with-reinforcement-learning-from-human-feedback)
- DPO: [https://arxiv.org/abs/2305.18290](https://arxiv.org/abs/2305.18290)
- DeepSeekMath / GRPO: [https://arxiv.org/abs/2402.03300](https://arxiv.org/abs/2402.03300)
- Toolformer: [https://arxiv.org/abs/2302.04761](https://arxiv.org/abs/2302.04761)
- MT-Bench / LLM-as-a-Judge: [https://arxiv.org/abs/2306.05685](https://arxiv.org/abs/2306.05685)
- RewardBench: [https://arxiv.org/abs/2403.13787](https://arxiv.org/abs/2403.13787)
