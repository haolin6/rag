# SFT/DPO 重做计划索引

本目录用于把四域 aligned generation 下的 SFT/DPO 重做流程拆成可执行阶段，方便后续用 Codex goal mode 分阶段推进、验收和复盘。

## 文档入口

- 主 spec：`docs/sft_dpo_rebuild/sft_dpo_rebuild_spec_zh.md`
- 执行协议：`docs/sft_dpo_rebuild/00_execution_protocol.md`
- 状态文件：`docs/sft_dpo_rebuild/sft_dpo_rebuild_state.yaml`

## 阶段文档

| Stage | 文档 | 目标 |
|---|---|---|
| S01 | `01_data_inventory_and_split.md` | 明确可用数据、禁用数据、切分规则和去污染规则 |
| S02 | `02_sft_dataset_build.md` | 构建四域英文 oracle-evidence SFT 训练集 |
| S03 | `03_dpo_dataset_build.md` | 构建四域英文 pairwise DPO 偏好数据 |
| S04 | `04_sft_training.md` | 用新 SFT 数据训练 aligned 四域 LoRA |
| S05 | `05_dpo_training.md` | 从新 SFT adapter 出发继续做 DPO |
| S06 | `06_evaluation_scorecard.md` | 对 base / new SFT / new DPO 做统一评测和归因 |

## 当前判断

旧 SFT/DPO 不是严格证明“微调无效”，而是暴露了训练分布和当前正式评测分布不一致：

- 旧 SFT：`studentaid` 单域、中文客服式 prompt、224 条。
- 旧 DPO：`studentaid + generic_customer_service`，中文 pairwise，66 条。
- 当前正式生成评测：`dmv / ssa / studentaid / va` 四域英文 oracle evidence，96 条，四类任务均衡。

因此重做顺序必须是：先重建四域英文训练/偏好数据，再训练，再用同一份 aligned generation dev 做最终比较。

