# 关键实验报告：Doc2Dial `studentaid` 第四轮 LoRA SFT（round4 boosters v1）

## 1. 实验目的

这轮实验是在 round3 的基础上继续做 very small patch，而不是再开一轮大规模数据扩充。

round3 已经证明：

- “误拒答”有明显修复
- 澄清表达更像客服
- 但多片段方向词和回答完整性仍然不够稳

因此 round4 的目标非常聚焦：

1. 修“最早 / 最晚 / 不是……但仍然……”这类方向性关系
2. 修“主结论说了，但动作 / 材料 / 提交对象没说全”的回答完整性
3. 在不大幅改动数据分布的情况下，看能否把 `studentaid` 这条线收口成当前单域样板

## 2. 训练内容

### 2.1 数据组成

- round3 训练集：`208` 条
- 新增 booster 样本：`16` 条
- 合并后总训练集：`224` 条

这 16 条 booster 分成两类：

- `directionality_precision`: `8`
- `completion_precision`: `8`

设计意图是：

- 不继续大范围扩样本
- 只打最窄的行为缺口
- 观察“小补丁”是否仍有收益

### 2.2 训练文件

- booster-only：
  - `data/processed/sft/sft_grounded_doc2dial_studentaid_round4_booster_messages_v1.jsonl`
- 合并训练集：
  - `data/processed/sft/sft_grounded_doc2dial_studentaid_messages_with_negatives_and_boosters_round4_v1.jsonl`

## 3. 训练配置

本轮仍保持与前几轮尽量一致，只调整训练数据。

关键参数：

- base model: `Qwen3-4B-Instruct-2507`
- finetuning type: `lora`
- `lora_rank = 8`
- `lora_alpha = 16`
- `lora_target = all`
- `learning_rate = 1e-4`
- `num_train_epochs = 3.0`
- `per_device_train_batch_size = 1`
- `gradient_accumulation_steps = 8`
- `bf16 = true`
- `val_size = 0.1`

## 4. 训练结果

### 4.1 本轮指标

- `train_loss = 1.3990319417073176`
- `eval_loss = 1.3103641271591187`
- `train_runtime = 189.2351s`
- `train_steps_per_second = 0.412`
- `global_step = 78`

### 4.2 Eval 趋势

- step `25`: `eval_loss = 1.4350751638412476`
- step `50`: `eval_loss = 1.3318229913711548`
- step `75`: `eval_loss = 1.3097974061965942`

### 4.3 与 round3 对比

round3：

- train_loss: `1.4664`
- eval_loss: `1.2469`
- samples: `208`

round4：

- train_loss: `1.3990`
- eval_loss: `1.3104`
- samples: `224`

从数值上看：

- `train_loss` 继续下降
- `eval_loss` 没有比 round3 更好

所以 round4 不能靠损失函数被定义为“更优版本”，必须结合 held-out 行为解释。

## 5. Held-out 验证结果

### 5.1 明显改善

- `studentaid_eval_v1_018`
  - 已能一起说出：
    - DACA 不符合联邦学生资助资格
    - 但仍可能申请州资助、院校资助、私人奖学金
- `studentaid_eval_v1_004`
  - 相比 round3，不再只说“联系贷款服务机构”
  - 能补出调整还款计划、延期还款、宽限期
- `studentaid_eval_v1_009`
  - 已能把家长资格和半时注册这两个关键条件拆开说
- `studentaid_eval_v1_012`
  - 会更明确地要求先确认合并后的贷款类型

### 5.2 局部修复，但还不彻底

- `studentaid_eval_v1_019`
  - round3 还把“最早”说成“最晚”
  - round4 已接近正确，但仍没把“最早可能在学期开始前10天发放”说得足够明确

### 5.3 仍未修好

- `studentaid_eval_v1_003`
  - 仍然没把“提交申请 + 提供材料 + 提交给 Nelnet”一次说全
- `studentaid_eval_v1_001`
  - 仍然没有稳定补出“学生费用由学校确定”这条次级信息

## 6. 这次结果怎么样

这轮实验是**小幅成功**，但不是“大幅跃迁”。

如果只看目标行为，它的价值很明确：

- 对照关系更稳了
- 部分流程题更完整了
- 澄清表达更自然了

但如果从“数值更优”看，它并不是最漂亮的一轮，因为：

- `eval_loss` 没继续下降
- 多片段复杂题仍没完全修透

## 7. 为什么会出现这种结果

### 7.1 小补丁更容易带来局部收益，而不是整体跃迁

这轮只有 `16` 条新增样本，目标非常窄。  
因此它最明显的改善只能出现在：

- directionality
- completion

而不会让所有题型一起提升。

### 7.2 多片段复杂题本身就不是容易一次修透的问题

像“最早 / 最晚”“不符合……但仍然……”这类题，本质上要求模型同时处理：

- 主结论
- 对照关系
- 方向词
- 次级补充信息

这比单点事实拒答要复杂得多。

### 7.3 round4 的价值更偏“收口”，不是“继续放大规模”

继续无限补 `studentaid` 样本，收益已经开始递减。  
round4 之所以有价值，是因为它证明：

- 当前单域样板已经从“会乱答”走到了“能被定向修正细节”
- 接下来更应该回到整体规划，补齐偏好对齐、tool/no-tool 和 failure taxonomy

## 8. 当前结论

这轮实验最准确的定义是：

**一次围绕 directionality / completion 的 round4 小幅补强实验。**

它的意义在于：

- 沿着同一条数据回流路线继续修正细节
- 让 `studentaid` 更接近“可收口的单域样板”

它不意味着：

- `studentaid` 还值得继续做很多轮深调
- doc2dial 的 4 个 domain 都要复制同样的迭代过程

## 9. 当前推荐决策

当前推荐把 round4 定义为：

**`studentaid` 单域样板的阶段性收口版本。**

原因不是它在所有数值上最好，而是：

- 它已经覆盖了 round1 到 round4 的关键行为修正路径
- 它比 round3 更适合拿来讲“如何用 held-out 暴露失败模式，再用小规模数据回流定向修复”

## 10. 下一步建议

1. 不再对 `studentaid` 做大规模扩样本
2. 如果还有必要，只做最后一次 very small patch
   - `4-6` 条方向词样本
   - `4-6` 条三段式完整回答样本
3. 项目主线切到：
   - `preference_data_v1`
   - `tool / no-tool` 决策
   - `failure_taxonomy`
4. 如果后续还要补 domain，只做一个轻量的 `ssa` baseline 验证，不复制 4 轮深调
