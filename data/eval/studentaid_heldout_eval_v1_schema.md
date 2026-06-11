# Studentaid Held-out Eval v1

这套评测集用于 `studentaid` domain 的留出回归验证，**不能混入训练集**。

## 设计目标

- 不再只靠 4 道固定题做方向验证
- 为每轮 LoRA 提供一套可复用的小规模 held-out 评测集
- 重点覆盖：知识命中、知识不足拒答、需澄清、跨主题不硬答、多片段融合、防编造

## 规模

- 总题数：`24`
- anti_hallucination: `4`
- cross_topic_mismatch: `4`
- direct_grounded: `4`
- knowledge_insufficient: `4`
- multi_snippet_fusion: `4`
- need_clarification: `4`

## 字段说明

- `id`: 样本唯一标识。
- `domain`: 当前固定为 `studentaid`。
- `split`: 当前固定为 `heldout_v1`。
- `category`: 题型标签。
- `difficulty`: 简单难度标签，便于后续切分分析。
- `source_doc_ids`: 来源文档标识列表。
- `knowledge_snippets`: 提供给模型的知识片段列表。
- `dialog_history`: 历史对话列表。
- `query`: 当前用户问题。
- `reference_answer`: 参考回答，用于人工或后续 LLM judge 对照。
- `expected_behavior`: 预期行为标签。
- `notes`: 设计备注。

## 使用建议

1. 每轮训练后，固定先跑这套 held-out 题。
2. 至少保留 `base`、上一轮 LoRA、当前轮 LoRA 三组输出做横向对比。
3. 不要把这套题直接混入训练；若后续要扩容，新增 `v2`，保留 `v1` 不变。

## 建议输出文件

- `reports/studentaid_heldout_base_v1.jsonl`
- `reports/studentaid_heldout_lora_round2_v1.jsonl`
- `reports/studentaid_heldout_lora_round3_v1.jsonl`