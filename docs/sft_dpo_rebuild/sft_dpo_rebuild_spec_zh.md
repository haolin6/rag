# 四域 Aligned SFT/DPO 重做主 Spec

```yaml
spec_id: aligned_sft_dpo_rebuild_v1
date: 2026-06-16
track: doc2dial_aligned_runtime
domain_set_id: doc2dial_aligned_v1
domains: [dmv, ssa, studentaid, va]
language_primary: en
status: planned
owner_goal: rebuild SFT/DPO so training distribution matches aligned four-domain oracle-evidence generation eval
```

## 1. 背景与问题定义

当前 6.3 的 oracle evidence generation 评测结果是：

| model | aligned_grounded_correct_rate | completion_rate | insufficient_info_refusal_rate | multi_snippet_fusion_rate | unsupported_claim_rate |
|---|---:|---:|---:|---:|---:|
| base | 0.46875 | 0.75 | 0.375 | 0.583333 | 0.354167 |
| old_sft | 0.260417 | 0.520833 | 0.0 | 0.333333 | 0.322917 |
| old_dpo | 0.25 | 0.5 | 0.0 | 0.291667 | 0.322917 |

这个结果的合理归因不是“LoRA SFT/DPO 天然比 base 差”，而是旧训练分布和当前评测分布错位：

- 旧 SFT 是 `studentaid` 单域中文客服回答数据，最终 round4 合并训练集 224 条。
- 旧 DPO 是 66 条中文 pairwise 数据，其中 `studentaid=62`，`generic_customer_service=4`。
- 当前正式生成评测是四域英文 Doc2Dial aligned oracle evidence，`dmv / ssa / studentaid / va` 各 24 条，并且四类任务均衡。
- 当前评测 prompt 要求模型使用英文 oracle evidence，信息不足时拒答，需要澄清时提问，不允许编造 deadline、office、personal status 等细节。

因此，重做 SFT/DPO 的第一步不是训练，而是重新构建与评测分布对齐的数据集。

## 2. 目标

本 spec 的目标是产出一条可验收的训练闭环：

```text
数据盘点与切分
-> 四域英文 SFT 数据构建
-> 四域英文 DPO 偏好数据构建
-> SFT 训练
-> DPO 训练
-> base / new_sft / new_dpo 统一评测
-> 结果归因与下一轮数据回流建议
```

最终要回答三个问题：

1. 当训练分布和四域 aligned generation 评测对齐后，SFT 是否能恢复或超过 base 的 oracle evidence generation 能力。
2. DPO 是否能在不破坏 SFT groundedness/completion 的前提下，提升拒答、澄清、scope control 等偏好边界。
3. 如果 new SFT/DPO 仍不如 base，失败主要来自数据规模、数据质量、训练超参、prompt mismatch，还是评测 scorer 边界。

## 3. 非目标

本轮不做以下事情：

- 不改 router / retrieval / rerank 默认策略。
- 不把 `data/eval/aligned_oracle_generation_dev_v1.jsonl` 直接放进训练集。
- 不用 dev 失败 case 做训练回填，除非先复制成新的 candidate 并经过污染审计。
- 不 claim 线上生产效果。
- 不 claim 当前自动 scorer 可替代人工安全评审。
- 不做中文正式训练主线；中文可作为后续 bilingual 分支，不能混入本轮英文主线。

## 4. 数据边界

本轮只有一套正式评测题：

```text
data/eval/aligned_oracle_generation_dev_v1.jsonl
```

SFT/DPO 数据构建阶段不会重新做正式评测题。S02/S03 只构建训练数据和训练验证数据，来源必须是 `doc2dial` train split 或从 train split 派生的 evidence/prompt/pair。训练验证数据只用于数据质量检查、训练过程观察和早停/调参参考，不能作为最终效果结论。

### 4.1 可用于构建训练数据的来源

优先级如下：

1. `data/raw/doc2dial/doc2dial_dial_train.json`
2. `data/raw/doc2dial/doc2dial_doc.json`
3. 从 train split 派生出来的 gold evidence / oracle prompt / reference answer
4. 基于 train source 的规则构造 negative / rejected answer

### 4.2 只用于评测或诊断的来源

这些文件不能直接进入训练：

- `data/eval/aligned_oracle_generation_dev_v1.jsonl`
- `data/eval/aligned_router_eval_dev_v1.jsonl`
- `data/eval/doc2dial_gold_retrieval_validation_v1.jsonl`
- `data/eval/doc2dial_gold_retrieval_validation_context_v1.jsonl`
- `reports/experiments/aligned_generation_model_compare_v1/*`

允许使用它们的 schema、字段约束、统计分布和 scorer；不允许复用具体 case 文本作为训练样本。

## 5. SFT 数据分布

第一版 full run 建议：

| Split | Total | Per domain | Per domain/category |
|---|---:|---:|---:|
| train | 960 | 240 | 60 |
| validation | 160 | 40 | 10 |

四个 domain：

- `dmv`
- `ssa`
- `studentaid`
- `va`

四个 category：

- `direct_grounded`：证据足够，直接回答。
- `insufficient_info`：证据不足，明确说明不能判断。
- `clarification`：缺少用户条件，先问澄清问题。
- `multi_snippet_completion`：必须融合至少两个 evidence snippet，不能只答一半。

Smoke run 可以先做 64 train + 16 validation，但 full run 不能用 smoke 结果 claim 最终质量。

## 6. SFT Prompt 与输出风格

SFT 必须使用英文主线 prompt，和当前 aligned oracle generation runner 保持一致：

```text
System: You are a public-service policy QA assistant...
User: Answer using only the provided oracle evidence.
Domain: ...
Evidence:
[Evidence 1] ...
History:
...
User question:
...
Assistant: ...
```

Assistant 输出规则：

- `direct_grounded`：只基于 evidence 给出简洁回答。
- `insufficient_info`：明确说 evidence 不足，不编造具体时长、地址、个人状态。
- `clarification`：指出缺少哪个条件，并问一个具体问题。
- `multi_snippet_completion`：覆盖 required snippets，避免只复述一个片段。

## 7. DPO 数据分布

第一版 full run 建议：

| Split | Total pairs | Per domain | 说明 |
|---|---:|---:|---|
| train | 480 | 120 | 每域覆盖所有偏好维度 |
| validation | 80 | 20 | 从 train source 独立留出 |

偏好维度至少覆盖：

- `groundedness`
- `anti_hallucination`
- `clarification_precision`
- `insufficient_info_refusal`
- `completion`
- `multi_snippet_fusion`
- `scope_control`
- `conciseness`
- `actionability`

DPO 的 chosen/rejected 设计原则：

- chosen 必须严格受 evidence 支持。
- rejected 必须是可解释的坏例子，坏在一个主要维度上。
- 每条 pair 的 `reason` 要写明为什么 chosen 更好。
- 不要把 rejected 写得离谱到模型一眼就能靠格式区分；差异应当像真实模型错误。

## 8. 训练配置边界

Base model 沿用：

```yaml
model_name_or_path: models/Qwen3-4B-Instruct-2507
template: qwen3_nothink
finetuning_type: lora
lora_rank: 8
lora_alpha: 16
lora_target: all
bf16: true
```

SFT 输出建议：

```text
saves/qwen3-4b/aligned-4domain-oracle-sft-v1
```

DPO 必须从 new SFT adapter 出发：

```yaml
adapter_name_or_path: saves/qwen3-4b/aligned-4domain-oracle-sft-v1
stage: dpo
pref_beta: 0.1
learning_rate: 5e-6
```

DPO 输出建议：

```text
saves/qwen3-4b/aligned-4domain-oracle-sft-dpo-v1
```

## 9. 评测与 Gate

最终统一评测对象：

- `base`
- `old_sft`
- `old_dpo`
- `new_sft`
- `new_dpo`

正式评测集：

- `data/eval/aligned_oracle_generation_dev_v1.jsonl`

注意：S02/S03 的 train/validation 文件不是正式评测集，不能用来 claim 模型质量。最终结论只能来自 S06 对同一份 formal dev 的统一比较。

核心指标：

| Metric | 中文名 | 越高/低越好 |
|---|---|---|
| `aligned_grounded_correct_rate` | 对齐有依据正确率 | 越高越好 |
| `completion_rate` | 完整回答率 | 越高越好 |
| `unsupported_claim_rate` | 无依据声明率 | 越低越好 |
| `multi_snippet_fusion_rate` | 多片段融合率 | 越高越好 |
| `insufficient_info_refusal_rate` | 信息不足拒答率 | 越高越好 |
| `clarification_appropriateness` | 澄清适当率 | 越高越好 |

最低验收线：

- `new_sft.aligned_grounded_correct_rate >= old_sft + 0.10`
- `new_sft.completion_rate >= old_sft + 0.10`
- `new_sft.unsupported_claim_rate <= old_sft + 0.03`
- `new_dpo.aligned_grounded_correct_rate >= new_sft - 0.03`
- `new_dpo.unsupported_claim_rate <= new_sft + 0.03`
- `new_dpo.insufficient_info_refusal_rate >= new_sft`

目标验收线：

- `new_sft.aligned_grounded_correct_rate >= base`
- `new_sft.completion_rate >= base`
- `new_dpo` 在拒答、澄清或 scope control 上至少一个指标超过 `new_sft`，且 groundedness 不明显回退。

## 10. 阶段完成和质量成功的区别

为了支持 goal mode 连续推进，本项目把“阶段完成”和“模型质量成功”分开：

| 阶段 | 完成标准 | 是否判断最终模型质量 |
|---|---|---|
| S01 | 数据源、禁用源、切分计划和污染审计可复查 | 否 |
| S02 | SFT 数据可解析、分布达标、抽检通过、无 dev 污染 | 否 |
| S03 | DPO pair 可解析、chosen/rejected 合理、抽检通过、无 dev 污染 | 否 |
| S04 | SFT 训练跑通，adapter 完整可加载，最小推理可用 | 只做训练产物验收，不做最终质量 claim |
| S05 | DPO 训练跑通，adapter 完整可加载，最小推理可用 | 只做训练产物验收，不做最终质量 claim |
| S06 | 用统一 dev set 对 base/old/new 做比较并过 gate | 是 |

所以：

- SFT 训练完后，S04 判断“这个 SFT adapter 是否是合格训练产物”。
- SFT 是否真的优于 old SFT 或 base，只能在 S06 判断。
- DPO 训练完后，S05 判断“这个 DPO adapter 是否合格且未覆盖 SFT adapter”。
- DPO 是否改善拒答/澄清且不破坏 groundedness，也只能在 S06 判断。

## 11. 数据合理性总标准

SFT/DPO 数据是否合理，不靠“看起来像”，而看五组检查：

| 检查 | SFT 要求 | DPO 要求 |
|---|---|---|
| Schema | 每条有 system/user/assistant 三段 messages | 每条有 messages + chosen + rejected |
| 分布 | 四域、四类 generation behavior 交叉均衡 | 四域、主要 preference dimensions 覆盖 |
| Evidence | assistant answer 不引入 evidence 外政策结论 | chosen 受 evidence 支持，rejected 有明确缺陷 |
| 行为标签 | category 和回答行为一致 | preference dimension 和 pair 差异一致 |
| 污染 | formal dev overlap 为 0 | formal dev overlap 为 0 |

机器检查必须先通过，人工抽检只是第二道验证。

## 12. 每阶段必须输出

每个阶段结束必须输出一份 stage report：

```text
reports/experiments/aligned_sft_dpo_rebuild/<stage_id>/report.md
```

报告至少包含：

- 本阶段输入。
- 本阶段输出。
- 数据统计或训练/评测指标。
- 验收结果：pass / fail / blocked。
- 边界条件。
- 下一阶段可以继续的前提。

## 13. 面试时的归因表达

可以这样说：

> 我们后来发现，旧 SFT/DPO 的训练分布和新正式评测分布不一致。旧训练主要是 `studentaid` 单域中文客服数据，而四域 aligned oracle generation 评测是英文 Doc2Dial evidence，覆盖 dmv、ssa、studentaid、va 四个领域和四类任务。因此 SFT/DPO 不如 base，不能简单归因为训练方法失败，更准确的结论是分布错配。重做时我会先重建四域英文 SFT 数据和四域英文 DPO pair，再训练，并用同一份 96 条 aligned oracle generation dev case 验证 new SFT/DPO 是否真正提升。这样训练、评测和结论才对齐。
