# 当前模型版本与下一步实验清单

## 1. 当前结论

这条项目主线目前不需要大回退。

- `studentaid round4 SFT` 已经是当前最合适的单域稳定基座。
- `round4 SFT + preference DPO` 是有效的增强实验分支，但暂时还不适合直接替代 `round4 SFT` 成为唯一主模型。
- 不建议回退到 `round1 / round2 / round3` 重新做主线。
- 也不建议回退到 `base` 重新思考整个回答侧路线。

一句话：

**回答生成主线保留 `round4 SFT`，偏好优化保留 `round4 + DPO`，项目主推进方向转向 tool/no-tool baseline 与后续轻量策略优化。**

## 2. 推荐保留的版本

### 2.1 主线基座模型

- 名称：`studentaid round4 SFT`
- 目录：`saves/qwen3-4b/doc2dial-studentaid-lora-sft-round4-boosters-v1`
- 定位：
  - 当前最稳定的单域 grounded 客服回答基座
  - 后续回答侧所有增强实验的默认起点
  - 面试和复盘时用于讲述“从 held-out 失败模式到数据回流修复”的主样板

推荐原因：

- 它已经覆盖了 `round1 -> round4` 的关键行为修正路径。
- 它的意义更像“阶段性收口版本”，而不是还要继续大规模扩样本。
- 它适合作为稳定对照模型继续向后做 preference 和策略实验。

### 2.2 有效增强实验分支

- 名称：`round4 SFT + preference DPO`
- 目录：`saves/qwen3-4b/preference-dpo-v2-from-studentaid-round4`
- 定位：
  - 回答侧偏好优化的当前有效证据
  - 用来证明“先 SFT 再 DPO”比“直接从 base 做 DPO”更合理
  - 作为后续回答风格与边界优化的实验分支保留

保留原因：

- 它没有破坏 `round4` 已有 grounded 能力。
- 它已经出现局部可见改善：
  - 澄清条件更完整
  - 拒答更贴证据边界
  - 少量题目表达更完整

但要注意：

- 它当前仍然是“局部增强”，不是“全面跃迁”。
- 所以它应该保留为增强分支，而不是直接替代主基座。

## 3. 不建议再当主线回退的版本

下面这些版本建议继续保留实验记录，但不再作为当前主线回退目标：

- `base model`
  - 原因：回答侧已经证明单靠 base 不足以承接当前 grounded 客服目标。
- `round1 / round2 / round3 SFT`
  - 原因：这些版本的价值主要在实验过程和对照，不在于重新作为主线起点。
- `base -> preference DPO`
  - 原因：已经证明不如 `round4 SFT -> DPO` 合理，更多是对照实验价值。

## 4. 现在不该做的事

### 4.1 不继续深挖 `studentaid` 多轮 SFT

原因：

- 当前 `studentaid` 已进入小修小补阶段。
- 再继续大量补 SFT，更容易变成局部修补，而不是整体策略提升。

### 4.2 不直接跳到重型 PPO / GRPO

原因：

- 回答侧虽然已经进入偏好优化区间，但 tool/no-tool 这条线还没有模型 baseline。
- 当前还缺：
  - `prompt_only_baseline`
  - `tool_decision_train_v1`
  - 更稳定的策略奖励或 judge 信号

所以现在直接做重型 RL，时机会偏早。

## 5. 当前推荐推进顺序

### Step 1

保留 `round4 SFT` 作为回答侧默认主模型。

### Step 2

保留 `round4 + DPO` 作为回答侧偏好增强分支，用于：

- 对比回答质量
- 记录“先 SFT 再 DPO”的证据
- 后续小批量高价值 preference pairs 的继续验证

### Step 3

推进 `tool/no-tool` 主线，不再回头重做回答侧 SFT。

当前最该做的是：

- `prompt_only_baseline`
- 与 `rule_router_v1` 做第一次正面对比

### Step 4

如果 `prompt_only_baseline` 明显弱于规则路由，再继续做：

- `tool_decision_train_v1`
- 轻量 LoRA router
- 再往后才考虑轻量 GRPO / RLOO

## 6. 目前最准确的项目状态

可以把当前项目阶段总结成：

1. `studentaid` 单域 grounded SFT 已经做够，达到阶段性收口。
2. 回答侧已经验证“从 SFT 切到 DPO”是对的。
3. 现在不需要回退重做回答侧主线。
4. 现在真正应该推进的是策略决策线，而不是继续在 `studentaid` 上深挖很多轮 SFT。

## 7. 最终执行建议

如果你现在只想记一句话，直接记这个：

**不用回退到早期版本。主线锚定 `round4 SFT`，保留 `round4 + DPO` 作为增强分支，下一步转去做 `tool/no-tool prompt baseline`。**
