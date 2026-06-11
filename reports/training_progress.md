# 训练进度总览

这份文档只保留当前项目最关键的里程碑实验，方便快速查看回答主线、偏好增强分支和 tool 路由分支的最新状态。

## 最新状态

- 最新回答侧主基座：`studentaid round4 SFT`
- 最新偏好增强分支：`round4 SFT + preference DPO`
- 最新策略侧训练结果：`tool_router_sft_v2`
- 当前最强路由基线：
  - `prompt_only_base` 在新 heldout 上最稳
  - `tool_router_sft_v2` 在专用训练后把 `action_accuracy` 和 `wrong_tool_rate` 往前推了一步
- 当前 gate 结论：
  - 不再继续深挖 `studentaid` SFT
  - 不进入 tool 轻量 RL
  - 先收口技术线，再进入 Day 9 / Day 10 的求职交付

## 里程碑记录

### 2026-04-13 | Doc2Dial `studentaid` round4 LoRA SFT

#### 训练范围

- domain: `studentaid`
- grounded SFT samples: `224`
- base model: `Qwen3-4B-Instruct-2507`

#### 关键参数

- finetuning type: `lora`
- lora rank: `8`
- lora alpha: `16`
- lora target: `all`
- learning rate: `1e-4`
- epochs: `3`
- batch size: `1`
- grad accumulation: `8`

#### 结果

- `train_loss = 1.3990`
- `eval_loss = 1.3104`
- `global_step = 78`

#### 结论

- 这是当前回答主线的稳定基座。
- 它已经把 grounded 回答、拒答、澄清和多片段完整性做到了可讲清楚的单域样板。
- 后续不再建议继续深挖很多轮 `studentaid` SFT。

#### 相关报告

- [round4 SFT 关键实验](</C:/Users/haolin6/Desktop/new project/reports/key_experiment_doc2dial_studentaid_lora_sft_round4_boosters_v1.md>)
- [round4 SFT 验证报告](</C:/Users/haolin6/Desktop/new project/reports/lora_grounding_validation_round4_boosters_v1.md>)

### 2026-04-14 | `round4 SFT -> preference DPO`

#### 训练范围

- preference pairs: `66`
- start adapter: `doc2dial-studentaid-lora-sft-round4-boosters-v1`
- domain: `studentaid + generic_customer_service`

#### 关键参数

- finetuning type: `lora`
- learning rate: `5e-6`
- epochs: `3`
- batch size: `1`
- grad accumulation: `4`

#### 结果

- `train_loss = 0.4540`
- `eval_loss = 0.0266`
- `global_step = 45`

#### 结论

- “先做 grounded SFT，再做 DPO”比“直接从 base 做 DPO”更合理。
- DPO 带来的是局部但真实的增强，不足以完全替代 `round4 SFT` 成为唯一主模型。
- 当前最合理的定位是：`round4 SFT` 为主基座，`round4 SFT + DPO` 为偏好增强分支。

#### 相关报告

- [SFT -> DPO 关键实验](</C:/Users/haolin6/Desktop/new project/reports/key_experiment_preference_dpo_from_studentaid_round4.md>)
- [SFT -> DPO 验证报告](</C:/Users/haolin6/Desktop/new project/reports/preference_dpo_from_studentaid_round4_validation.md>)

### 2026-04-18 | Tool Router SFT v1

#### 训练范围

- dataset: `tool_decision_train_v1_router_messages`
- train samples: `96`

#### 结果

- `train_loss = 1.2084`
- `eval_loss = 0.0732`

#### 路由表现

在旧 `tool_decision_eval_v1` 上：

- `tool_decision_accuracy = 0.9167`
- `tool_selection_accuracy = 0.8750`
- `clarification_accuracy = 0.8333`
- `action_accuracy = 0.8333`

#### 结论

- 专用 router 训练链路已经跑通。
- 但 v1 训练和 v1 小评测还不足以把模型和已有 prompt router 拉开明显差距。

#### 相关报告

- [tool router v1 报告](</C:/Users/haolin6/Desktop/new project/reports/tool_router_sft_v1_report.md>)

### 2026-04-20 | Tool Router SFT v2

#### 训练范围

- dataset: `tool_decision_train_v2_router_messages`
- train samples: `120`
- boosters focused on:
  - clarification boundary
  - no-tool explanation vs retrieve_policy
  - personal status vs generic policy

#### 结果

- `train_loss = 0.9928`
- `eval_loss = 0.0467`

#### 新 heldout / challenge 表现

在 `tool_decision_heldout_v2` 上：

- `tool_decision_accuracy = 0.9792`
- `tool_selection_accuracy = 0.9688`
- `clarification_accuracy = 0.6667`
- `action_accuracy = 0.9583`
- `wrong_tool_rate = 0.0312`

在 `tool_decision_challenge_v1` 上：

- `tool_decision_accuracy = 0.9167`
- `tool_selection_accuracy = 1.0000`
- `clarification_accuracy = 0.7500`
- `action_accuracy = 0.9167`
- `unnecessary_tool_call_rate = 0.2222`

#### 结论

- `tool_router_sft_v2` 确实把 `action_accuracy` 和 `wrong_tool_rate` 往前推了一步。
- 但 `clarification_accuracy` 仍低于 `0.85` gate，因此当前不满足进入 tool 轻量 RL 的条件。
- 这轮实验的价值是：给出了“为什么现在不该进 RL”的明确量化证据。

#### 相关报告

- [tool router v2 报告](</C:/Users/haolin6/Desktop/new project/reports/tool_router_sft_v2_report.md>)
- [tool 轻量 RL gate 报告](</C:/Users/haolin6/Desktop/new project/reports/tool_light_rl_gate_report.md>)
- [当前系统 alignment scorecard](</C:/Users/haolin6/Desktop/new project/reports/alignment_scorecard_current_system_v2.md>)

## 当前推荐主线

1. 回答生成主线固定为 `studentaid round4 SFT`
2. 偏好增强分支保留 `round4 SFT + DPO`
3. 不再继续深挖新的 `studentaid` SFT 数据
4. tool 线暂时收口在 `tool_router_sft_v2`
5. 因 clarification gate 未过，当前不进入 tool 轻量 RL
6. 接下来优先做 Day 9 / Day 10 的讲稿、Q&A、流程图与简历材料
