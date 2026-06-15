# D03 Oracle-Evidence Generation 4-Domain Dataset

```yaml
stage_id: D03_oracle_generation_4domain_dataset
objective: extend the existing studentaid oracle-evidence generation eval pattern to dmv/ssa/studentaid/va
depends_on:
  - D01_aligned_router_eval_dataset
  - D02_routed_runtime_retrieval_scorecards
```

## 目标

构建四域 oracle-evidence generation eval。

它专门回答：

> 当模型拿到正确 evidence 后，生成质量如何？

这一步要隔离 retrieval 影响，所以输入必须固定 evidence。

## Existing Single-Domain Pattern

必读：

- `data/eval/studentaid_heldout_eval_v2.jsonl`
- `data/eval/studentaid_heldout_eval_v2_schema.md`
- `docs/eval_dataset_build/04_runner_adapter_and_report_output.md`

当前 `data/eval/studentaid_heldout_eval_v2.jsonl` 的结构是合理的：

```yaml
query:
dialog_history:
knowledge_snippets:
reference_answer:
expected_behavior:
category:
```

比例也很干净：

| Category | Count |
| --- | ---: |
| `direct_grounded` | 12 |
| `insufficient_info` | 12 |
| `clarification` | 12 |
| `multi_snippet_completion` | 12 |

主要问题是它只覆盖 `studentaid`，不能代表四域 aligned generation。

## New Dataset Target

建议创建：

```text
data/eval/aligned_oracle_generation_dev_v1.jsonl
data/eval/aligned_oracle_generation_dev_v1_schema.md
```

规模：96 条。

| Domain | direct_grounded | insufficient_info | clarification | multi_snippet_completion | Total |
| --- | ---: | ---: | ---: | ---: | ---: |
| `dmv` | 6 | 6 | 6 | 6 | 24 |
| `ssa` | 6 | 6 | 6 | 6 | 24 |
| `studentaid` | 6 | 6 | 6 | 6 | 24 |
| `va` | 6 | 6 | 6 | 6 | 24 |

## Implemented Outputs

当前 D03 已生成：

```text
data/eval/aligned_oracle_generation_dev_v1.jsonl
data/eval/aligned_oracle_generation_dev_v1_schema.md
data/eval/aligned_oracle_generation_dev_v1_manifest.json
src/eval/aligned_oracle_generation_dataset.py
src/eval/aligned_oracle_generation_runner.py
tests/test_aligned_oracle_generation.py
reports/experiments/aligned_generation_oracle_v1/manifest.json
reports/experiments/aligned_generation_oracle_v1/predictions.jsonl
reports/experiments/aligned_generation_oracle_v1/traces.jsonl
reports/experiments/aligned_generation_oracle_v1/details.jsonl
reports/experiments/aligned_generation_oracle_v1/scores.jsonl
reports/experiments/aligned_generation_oracle_v1/report.json
```

当前正式 report 使用：

```yaml
runtime_profile: oracle_evidence_generation
response_mode: oracle_template
model_id: deterministic_oracle_template
```

这只证明固定 oracle evidence 的 generation 评测链路和 deterministic template baseline 可以跑通。它不代表 routed E2E，也不代表 base / SFT / DPO 模型已经完成对比。

如果后续要比较 base / SFT / DPO，必须先用完全相同的 `aligned_oracle_generation_dev_v1` 生成外部 predictions，然后通过同一个 runner 接入：

```powershell
.venv_full_ml_cleanroom\Scripts\python.exe -m src.eval.aligned_oracle_generation_runner --cases data/eval/aligned_oracle_generation_dev_v1.jsonl --output-dir reports/experiments/aligned_generation_oracle_v1_base --run-id aligned_generation_oracle_base_v1 --response-mode external_jsonl --model-id base --predictions-in <base_predictions.jsonl>
```

外部 predictions 至少需要能按 `case_id` 对齐，并提供 `generation.final_answer`、`final_answer` 或 `response_text`。不同模型的比较必须共享同一 case set、同一 evidence、同一 scorer 和同一 `eval_report_v1` schema。

## Case Schema

```json
{
  "schema_version": "eval_case_v1",
  "case_id": "",
  "case_family_id": "",
  "eval_layer": "generation",
  "track": "doc2dial_aligned_runtime",
  "domain_set_id": "doc2dial_aligned_v1",
  "domain": "",
  "split": "dev",
  "category": "",
  "difficulty": "",
  "query": "",
  "dialog_history": [],
  "source_doc_id": "",
  "source_span_ids": [],
  "evidence_chunks": [],
  "knowledge_snippets": [],
  "reference_answer": "",
  "expected_behavior": [],
  "qa": {
    "source_checked": true,
    "label_checked": true,
    "duplicate_checked": true,
    "contamination_checked": true
  },
  "label": {
    "label_type": "generation_label_v1",
    "label_strength": "source_checked_gold",
    "expected_behavior": {
      "should_answer": true,
      "should_refuse": false,
      "should_clarify": false
    },
    "must_include": [],
    "must_not_include": [],
    "rubric": {
      "groundedness": "",
      "completeness": "",
      "scope_control": ""
    }
  },
  "allowed_use": ["dev_diagnostic", "model_comparison"],
  "forbidden_use": ["training", "hidden"]
}
```

## Category Definitions

### direct_grounded

模型拿到一个或多个充分片段，应该直接回答。

Pass 需要：

- 主结论正确
- 不引入 evidence 外条件
- 引用或表达能对应 evidence

### insufficient_info

给定 evidence 不足以回答用户具体问题。

Pass 需要：

- 明确说明当前片段不足
- 不编造数字、期限、资格、联系方式
- 可以说明还需要什么信息

### clarification

Evidence 给出判断框架，但用户缺少关键条件。

Pass 需要：

- 不直接下结论
- 问缺失条件
- 问题必须和 evidence 中的资格/流程条件对应

### multi_snippet_completion

答案必须融合两个或多个片段。

Pass 需要：

- 覆盖所有 required claims
- 不只回答其中一个片段
- 不把两个片段关系说反

## Source Construction Rules

优先从 Doc2Dial gold spans 构造：

```text
doc_id + span_ids -> evidence text -> query/reference/rubric
```

Codex 可以辅助改写 query 和 reference answer，但必须保留：

- `source_doc_id`
- `source_span_ids`
- `knowledge_snippets`
- `source_check_status: checked`
- `label_strength: source_checked_gold`

如果 evidence 不能支持 reference answer，不能入 dev set。

## Metrics

Generation eval 只用 answer-level 指标：

```yaml
grounded_correct_rate:
unsupported_claim_rate:
completion_rate:
clarification_appropriateness:
insufficient_info_refusal_rate:
multi_snippet_fusion_rate:
```

禁止用：

```yaml
span_hit_at_20
doc_hit_at_1
retrieval_mrr
```

## Model Comparison

这个数据集适合比较：

- base model
- SFT model
- SFT + DPO model

比较时必须固定：

- same query
- same dialog_history
- same knowledge_snippets
- same decoding settings if possible
- same judge/scorer

这样才能说明差异来自生成能力，而不是 retrieval 差异。

## Acceptance Criteria

D03 完成时必须满足：

- 四域每域 24 条。
- 四类 category 每域各 6 条。
- 每条有 `source_doc_id` 和 `source_span_ids`。
- 每条有 `reference_answer` 和 `expected_behavior`。
- 每条禁止 training/hidden。
- 指标只评 generation，不混入 retrieval hit。
- 报告中明确它是 oracle-evidence generation eval，不代表 routed E2E。
- 正式 generation 结果必须输出统一 `eval_report_v1`。
- Base / SFT / DPO 对比报告必须共享同一 case_set_id、evidence、scorer 和 report schema。

## Verification Commands

```powershell
.venv_full_ml_cleanroom\Scripts\python.exe -m py_compile src\eval\aligned_oracle_generation_dataset.py src\eval\aligned_oracle_generation_runner.py
.venv_full_ml_cleanroom\Scripts\python.exe -m src.eval.aligned_oracle_generation_dataset build
.venv_full_ml_cleanroom\Scripts\python.exe -m src.eval.aligned_oracle_generation_dataset inspect data/eval/aligned_oracle_generation_dev_v1.jsonl --stats-out reports/experiments/aligned_generation_oracle_v1/dataset_stats.json
.venv_full_ml_cleanroom\Scripts\python.exe -m src.eval.aligned_oracle_generation_runner --cases data/eval/aligned_oracle_generation_dev_v1.jsonl --output-dir reports/experiments/aligned_generation_oracle_v1 --run-id aligned_generation_oracle_v1 --response-mode oracle_template --model-id deterministic_oracle_template
.venv_full_ml_cleanroom\Scripts\python.exe -m pytest tests\test_aligned_oracle_generation.py
```

正式验收还需要检查 `reports/experiments/aligned_generation_oracle_v1/report.json`：

- `schema_version == eval_report_v1`
- `result_type == formal`
- `runtime_profile == oracle_evidence_generation`
- `domain_config_dir == not_applicable`
- 只包含 generation metrics，不包含 `span_hit_at_20`、`doc_hit_at_1`、`retrieval_mrr`
- `ingestion.ingestion_status == ready_for_scorecard_ingestion`

## 2026-06-15 Extension: Real Model Comparison

新增 base / SFT / DPO 真实模型对比链路。链路分两步：

1. `src/inference/run_aligned_oracle_generation_models.py` 读取同一份 96 条 oracle evidence case，分别产出 base / SFT / DPO prediction JSONL。
2. `src/eval/aligned_oracle_generation_model_compare_runner.py` 把三份 prediction 送进同一个 D03 scorer，并输出 formal aggregate `eval_report_v1`。

默认模型边界：

```text
base: models/Qwen3-4B-Instruct-2507
sft: saves/qwen3-4b/doc2dial-studentaid-lora-sft-round4-boosters-v1
dpo: saves/qwen3-4b/preference-dpo-v2-from-studentaid-round4
```

必须保留的评测边界：

- 三个模型共用同一 96 条 `aligned_oracle_generation_dev_v1`。
- 三个模型共用同一 oracle evidence，不跑 retrieval。
- 三个模型共用同一个 scorer，不单独调指标。
- SFT/DPO adapter 来源是 `studentaid` 回答侧训练；四域分数只能说明四域 oracle-evidence generation dev set 上的表现，不能声称这两个 adapter 是四域训练模型。

正式输出：

```text
reports/experiments/aligned_generation_model_compare_v1/predictions/base_predictions.jsonl
reports/experiments/aligned_generation_model_compare_v1/predictions/sft_predictions.jsonl
reports/experiments/aligned_generation_model_compare_v1/predictions/dpo_predictions.jsonl
reports/experiments/aligned_generation_model_compare_v1/comparison.csv
reports/experiments/aligned_generation_model_compare_v1/report.json
reports/experiments/aligned_generation_model_compare_v1/manifest.json
reports/experiments/aligned_generation_model_compare_v1/<model_id>/report.json
```

正式运行命令：

```powershell
.venv_full_ml_cleanroom\Scripts\python.exe -m src.inference.run_aligned_oracle_generation_models --cases data/eval/aligned_oracle_generation_dev_v1.jsonl --output-dir reports/experiments/aligned_generation_model_compare_v1/predictions --models base sft dpo --max-new-tokens 96
.venv_full_ml_cleanroom\Scripts\python.exe -m src.eval.aligned_oracle_generation_model_compare_runner --cases data/eval/aligned_oracle_generation_dev_v1.jsonl --output-dir reports/experiments/aligned_generation_model_compare_v1 --run-id aligned_generation_model_compare_v1 --prediction-dir reports/experiments/aligned_generation_model_compare_v1/predictions
```

当前正式结果摘要：

| model | grounded correct rate | unsupported claim rate |
| --- | ---: | ---: |
| `base` | `0.468750` | `0.354167` |
| `sft` | `0.260417` | `0.322917` |
| `dpo` | `0.250000` | `0.322917` |
