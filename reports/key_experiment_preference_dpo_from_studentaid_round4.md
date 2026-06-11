# 从 Studentaid Round4 SFT 出发的 Preference DPO 实验报告

## 实验定位

这次实验不是再次从 `base` 直接做偏好训练，而是把当前单域最强的 `studentaid round4 SFT` 作为起点，再叠一轮 `preference_data_v2` 的 LoRA DPO，验证：

1. 先学 grounded 客服回答，再学偏好边界，是否比“直接从 base 做 DPO”更有效。
2. 这轮偏好训练能否在不破坏 `round4` 已有 grounded 能力的前提下，带来更明显的回答侧变化。

- base model: `Qwen3-4B-Instruct-2507`
- 起始 adapter: `saves/qwen3-4b/doc2dial-studentaid-lora-sft-round4-boosters-v1`
- 输出目录: `saves/qwen3-4b/preference-dpo-v2-from-studentaid-round4`
- 训练环境: `new_project`

## 训练数据

这轮使用的数据和首轮 preference DPO 相同，仍然是 `preference_data_v2` 导出的 `66` 条 pairwise DPO 样本：

- 源数据: `data/preference/preference_data_v2.jsonl`
- DPO 导出数据: `data/preference/preference_data_v2_dpo_openai.jsonl`
- 总样本数: `66`
- train: `59`
- eval: `7`
- domain: `studentaid + generic_customer_service`

这意味着这次对比的核心变量不是“数据变了”，而是“初始化起点变了”。

## 训练配置

- 配置文件: `configs/llamafactory/qwen3_preference_dpo_from_studentaid_round4.yaml`
- stage: `dpo`
- finetuning_type: `lora`
- adapter_name_or_path: `doc2dial-studentaid-lora-sft-round4-boosters-v1`
- create_new_adapter: `false`
- lora_rank: `8`
- lora_alpha: `16`
- lora_target: `all`
- pref_beta: `0.1`
- pref_loss: `sigmoid`
- cutoff_len: `1280`
- max_samples: `66`
- per_device_train_batch_size: `1`
- gradient_accumulation_steps: `4`
- learning_rate: `5e-6`
- num_train_epochs: `3`
- val_size: `0.1`
- bf16: `true`

这里最关键的设置有两个：

1. `adapter_name_or_path` 指向 `round4 SFT` adapter。
2. `create_new_adapter: false`，表示不是重新随机建一个 LoRA，而是在现有 SFT adapter 上继续更新。

## 训练结果

本次训练顺利完成，没有出现数据读取、adapter 装载或 checkpoint 保存异常。

核心结果如下：

- epoch = `3.0`
- global_step = `45`
- train_loss = `0.45395138627953`
- eval_loss = `0.02661859802901745`
- train_runtime = `79.1411s`
- eval_runtime = `1.4259s`
- train_samples_per_second = `2.237`
- eval_rewards/accuracies = `1.0`
- eval_rewards/margins = `6.982415676116943`

## Eval 趋势

这轮的验证趋势比“从 base 直接做 DPO”更强：

- step `10`: `eval_loss = 0.0290`
- step `20`: `eval_loss = 0.0276`
- step `30`: `eval_loss = 0.0261`
- step `40`: `eval_loss = 0.0262`
- final eval: `eval_loss = 0.0266`

可以看到：

- `eval_rewards/accuracies` 从第一次评估开始就已经是 `1.0`
- `eval_loss` 在整个训练过程中稳定维持在极低区间
- 说明同一份 preference 数据，在 `round4 SFT` 初始化下更容易被当前策略吸收

## 与“直接从 base 做 DPO”的对比

和上一轮 `preference-dpo-v2` 相比，这轮最明显的变化不是样本量，而是起点：

- 上一轮: `base -> DPO`
- 这一轮: `round4 SFT -> DPO`

训练侧对比非常明显：

- 上一轮 final `eval_loss = 0.6158`
- 这一轮 final `eval_loss = 0.0266`

这说明在相同 preference 数据上，`round4 SFT` 已经提供了更接近偏好目标的回答分布，DPO 更像“在已有 grounded 能力上做边界微调”，而不是从零把整套偏好重新压进模型里。

## 推理与评测结论

推理侧表现比“base -> DPO”那轮更有可见变化，但依然不是全面跃迁。

正向点：

- 在 `6` 条 probe 里，若干案例开始出现更明确的偏好化改写，而不只是和原模型完全持平。
- 在 held-out 24 题中，共有 `11` 条输出相对 `round4` 发生变化。
- 变化里最有价值的是：
  - `need_clarification` 题有几条变得更具体，例如更完整地指出“继父母/半时注册/符合条件学校”等缺失条件。
  - 部分 `anti_hallucination` 题的拒答表述更贴当前片段，不再泛泛而谈。
  - 少数直答题变得更完整，例如把“联邦学生资助”说全，而不只说“申请资格”。

仍然偏弱的地方：

- 很多题还是和 `round4` 完全相同，说明这轮 DPO 改动主要集中在少量表达边界上。
- 情绪安抚题虽然更少出现无限追问，但也出现了“过度套用知识片段话术”的问题，客服味变强的同时，灵活度不够。
- 个别澄清题仍然没把“该问什么”问到最精确，比如 `17,500 美元` 那题仍偏结论化，没有把缺失条件拆得足够清楚。

## 为什么会得到这样的结果

我对这轮结果的解释是：

1. `round4 SFT` 已经把模型带到更接近目标分布的位置。
   - 所以 DPO 不再需要先修 grounded 基础能力，而是可以更集中地修“表达边界、澄清精度、拒答风格”。

2. 当前 `66` 条 preference pairs 对“局部纠偏”是够用的。
   - 它不足以让模型全面换风格。
   - 但足以在一些高频偏好边界上产生更可见的改动。

3. 这轮数据仍然偏小，而且缺少独立 held-out preference eval。
   - 所以训练指标极好，并不等于整体问答质量已经大幅提升。
   - 真正的价值仍然要看固定 probe 和 held-out 上是否出现稳定改进。

## 当前阶段结论

一句话概括：

**从 `studentaid round4 SFT` 出发再做 DPO，确实比“直接从 base 做 DPO”更合理，也更容易在回答层面看到一些正向变化；但当前提升仍然是局部增强，不足以说明偏好对齐已经成为新的主增益来源。**

## 下一步建议

1. 如果继续做 preference 线，不要立刻盲目扩到很大数据量。
2. 更值得做的是补一小批“高价值偏好边界”样本：
   - 同理心 + 下一步，但不要机械套“当前知识片段”
   - 需要澄清时，明确指出缺失条件
   - 简洁客服式表达，避免长政策说明文
3. 同时保留这轮结果，作为“先 SFT 再 DPO”的有效证据，后面可以和 tool/no-tool 决策线并行推进。
