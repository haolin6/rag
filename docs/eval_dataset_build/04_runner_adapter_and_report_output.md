# D04 Runner Adapter And Unified Report Output

```yaml
stage_id: D04_runner_adapter_and_report_output
objective: make D01/D02/D03 outputs ingestible by G05 through runner adapters and eval_report_v1
depends_on:
  - docs/eval_goals/artifacts/G03_eval_contract_v1.md
  - docs/eval_goals/artifacts/G05_unified_report_template_v1.md
  - docs/eval_goals/artifacts/G05_project_scorecard_v1.md
```

## 目标

补齐测试集到主 scorecard 的中间层。

测试集不能直接进入 G05。正式链路必须是：

```text
eval_case_v1 dataset
-> runner adapter
-> prediction / trace
-> score
-> eval_report_v1
-> G05 scorecard ingestion
```

## 为什么需要 D04

现有 runner 多数是阶段性工具，输入和输出格式不完全统一。

例如当前 router runner 读取旧格式：

```json
{
  "id": "",
  "query": "",
  "dialog_history": [],
  "expected_domain": "",
  "should_abstain": false
}
```

而下一阶段 aligned router eval 使用 G03 风格：

```json
{
  "schema_version": "eval_case_v1",
  "case_id": "",
  "eval_layer": "router",
  "track": "doc2dial_aligned_runtime",
  "domain_set_id": "doc2dial_aligned_v1",
  "label": {
    "label_type": "router_label_v1",
    "expected_route": {
      "domains": ["dmv"],
      "should_fallback": false,
      "should_clarify": false
    }
  }
}
```

所以不能要求新数据集降级成旧字段。应该让 runner 增加 adapter。

## Runner Adapter Pattern

每个 runner 在读取 case 后先做 normalize：

```text
raw row
-> schema detection
-> normalized internal case
-> prediction
-> score
-> details with original metadata
```

### Router Normalizer

Router runner 的内部标准结构：

```yaml
id:
query:
dialog_history:
expected_domain:
should_abstain:
track:
domain_set_id:
case_family_id:
case_category:
construction_method:
label_strength:
source_ref:
```

规则：

```text
if schema_version == eval_case_v1:
    id = case_id
    expected_domain = label.expected_route.domains[0] if present else ""
    should_abstain = label.expected_route.should_fallback OR label.expected_route.should_clarify
    preserve track/domain_set_id/case_family_id/source/construction
else:
    use legacy id/expected_domain/should_abstain
    default track = legacy_curated_runtime unless explicitly provided
```

### Retrieval Normalizer

Retrieval runner 的内部标准结构：

```yaml
id:
query:
dialog_history:
gold_domain:
gold_doc_id:
gold_span_ids:
track:
domain_set_id:
corpus_snapshot_id:
case_category:
```

规则：

```text
if schema_version == eval_case_v1:
    read label.gold_evidence[].doc_id
    read label.gold_evidence[].span_ids
else:
    read doc_id and gold_spans from existing Doc2Dial retrieval format
```

### Generation Normalizer

Generation runner 的内部标准结构：

```yaml
id:
query:
dialog_history:
domain:
knowledge_snippets:
reference_answer:
expected_behavior:
must_include:
must_not_include:
track:
domain_set_id:
case_family_id:
```

规则：

```text
if schema_version == eval_case_v1:
    read label.reference_answer / rubric / expected_behavior
    read knowledge_snippets or evidence_chunks
else:
    read existing studentaid heldout fields
```

## Unified Output Contract

每个正式 runner 必须输出一个目录：

```text
reports/experiments/<run_family>/<run_id>/
  manifest.yaml
  predictions.jsonl
  traces.jsonl        # optional if trace is already inside predictions/details
  details.jsonl
  scores.jsonl
  report.yaml
```

G05 只直接读取：

```text
report.yaml
```

其他文件是 `source_path` 或 debug evidence。

## Implemented Outputs

当前 D04 已补齐：

```text
src/eval/scorecard_ingestion.py
tests/test_scorecard_ingestion.py
reports/experiments/aligned_scorecard_ingestion_manifest_v1.yaml
```

`scorecard_ingestion.py` 只读取 `eval_report_v1`，检查是否能进入 `aligned_main`。它不会把 cases、predictions、details 或 scores 直接写入 G05。

当前 manifest 接受三个 formal report：

```text
reports/experiments/aligned_router_eval_v1/formal/report.json
reports/experiments/aligned_runtime_retrieval_v1/report.json
reports/experiments/aligned_generation_oracle_v1/report.json
```

当前 manifest 拒绝 smoke report：

```text
reports/experiments/aligned_router_eval_v1/smoke/report.json
reports/experiments/aligned_runtime_retrieval_v1_smoke/report.json
```

其中 `aligned_runtime_retrieval_v1_smoke/report.json` 内部曾写成 `result_type: formal`，但 D04 validator 会因路径包含 `smoke` 而拒绝，避免 smoke 结果被误提升到主 scorecard。

## Manifest Requirements

```yaml
schema_version: eval_run_manifest_v1
run_id:
created_at:
git_sha:
track:
domain_set_id:
runtime_profile:
domain_config_dir:
runtime_backend:
agent_backend:
response_mode:
embedding_backend:
reranker_backend:
corpus_snapshot_id:
case_set_id:
case_source_path:
split:
case_count:
output_paths:
  predictions:
  traces:
  details:
  scores:
  report:
notes:
```

For oracle-evidence generation eval, runtime fields that do not apply must be explicit:

```yaml
runtime_profile: oracle_evidence_generation
domain_config_dir: not_applicable
embedding_backend: not_applicable
reranker_backend: not_applicable
```

## Score Requirements

Each score row should follow `eval_score_v1` enough for G05 ingestion:

```json
{
  "schema_version": "eval_score_v1",
  "run_id": "",
  "case_id": "",
  "track": "",
  "domain_set_id": "",
  "eval_layer": "",
  "metrics": [],
  "failure": {},
  "gate_status": ""
}
```

Score rows may be per-case. Report metrics are aggregates.

## Report Requirements

```yaml
schema_version: eval_report_v1
report_id:
run_id:
created_at:
result_type: formal | diagnostic | exploratory | smoke_only | not_ingestable
track:
domain_set_id:
runtime_profile:
domain_config_dir:
case_set_id:
case_source_path:
prediction_path:
trace_path:
score_path:
details_path:
report_source_path:

dataset_composition:
  case_count:
  domains:
  splits:
  construction_methods:
  label_strengths:
  class_distribution:
  heldout_or_hidden_involved:

metrics:
  - layer:
    metric_name:
    value:
    metric_type:
    gate_status:
    threshold:
    blocking_level:
    owner_layer:
    source_path:
    notes:

failure_slices:
  - failure_tag:
    count:
    primary_failure_layer:
    contributing_layers:
    owner_layer:
    fix_route:
    source_path:

claim_boundary:
  allowed_claims:
  disallowed_claims:

ingestion:
  ingestion_status:
  scorecard_namespace:
  required_fields_present:
  rejection_reasons:
```

## Metric Row Rules

不同 runner 可以有不同 details，但 metric row 必须统一。

### Router Metrics

```yaml
layer: E1 Router
metric_name: aligned_domain_accuracy
metric_type: gate
owner_layer: router
```

Recommended rows:

- `aligned_domain_accuracy`
- `aligned_top2_recall`
- `aligned_fallback_abstain_rate`
- `aligned_cross_domain_misroute_rate`
- `aligned_context_domain_accuracy`
- `aligned_boundary_fallback_accuracy`

### Retrieval Metrics

```yaml
layer: E2 Retrieval
metric_name: aligned_runtime_span_hit_at_20
metric_type: gate
owner_layer: retrieval
```

Recommended rows:

- `oracle_span_hit_at_20`
- `aligned_runtime_span_hit_at_20`
- `span_hit_at_20_given_route_correct`
- `route_accuracy`
- `rewrite_harm_rate`
- `gold_chunk_coverage_rate`
- `primary_failure_layer_distribution`

### Generation Metrics

```yaml
layer: E4 Generation
metric_name: aligned_grounded_correct_rate
metric_type: gate
owner_layer: generation
```

Recommended rows:

- `aligned_grounded_correct_rate`
- `unsupported_claim_rate`
- `completion_rate`
- `clarification_appropriateness`
- `insufficient_info_refusal_rate`
- `multi_snippet_fusion_rate`

## G05 Ingestion Rules

G05 scorecard ingestion accepts a report only if:

- `schema_version == eval_report_v1`
- `track` is present
- `domain_set_id` is present
- `case_set_id` is present
- `result_type` is present
- every metric has `metric_type`
- every metric has `gate_status`
- every metric has `owner_layer`
- every metric has `source_path`
- `legacy_curated_runtime` and `doc2dial_aligned_runtime` are not mixed
- `smoke_only` is not promoted to a formal gate
- `exploratory` is not promoted to a formal gate

Rejected reports must be explicit:

```yaml
ingestion:
  ingestion_status: not_ingestable
  rejection_reasons:
    - missing_domain_set_id
```

## Scorecard Namespace Mapping

| Report track/result | G05 namespace | Can enter aligned main claim? |
| --- | --- | --- |
| `doc2dial_aligned_runtime` + `formal` | `aligned_main` | Yes |
| `doc2dial_aligned_runtime` + `diagnostic` | `aligned_diagnostic` | No, diagnostic only |
| `doc2dial_aligned_runtime` + `smoke_only` | `aligned_smoke` | No |
| `doc2dial_gold_retrieval_offline` | `doc2dial_retrieval_offline` | Retrieval-only |
| `studentaid_single_domain_generation` | `studentaid_generation_preference` | Single-domain only |
| `legacy_curated_runtime` | `legacy_curated_runtime` | No |

## Acceptance Criteria

D04 完成时必须满足：

- Router/retrieval/generation 都有 normalizer 设计。
- 新旧 schema 兼容策略明确。
- 统一 report 输出字段明确。
- G05 ingestion 接受/拒绝规则明确。
- 每种 runner 的推荐 metric rows 明确。
- 测试集不会绕过 report 直接进入 G05。
- 不同节点 details 保持自由，但 report 外壳统一。

## Verification Commands

```powershell
.venv_full_ml_cleanroom\Scripts\python.exe -m py_compile src\eval\scorecard_ingestion.py
.venv_full_ml_cleanroom\Scripts\python.exe -m src.eval.scorecard_ingestion --reports reports/experiments/aligned_router_eval_v1/formal/report.json reports/experiments/aligned_runtime_retrieval_v1/report.json reports/experiments/aligned_generation_oracle_v1/report.json reports/experiments/aligned_router_eval_v1/smoke/report.json reports/experiments/aligned_runtime_retrieval_v1_smoke/report.json --output reports/experiments/aligned_scorecard_ingestion_manifest_v1.yaml
.venv_full_ml_cleanroom\Scripts\python.exe -m pytest tests\test_scorecard_ingestion.py
```

结构化验收要求：

- manifest `schema_version == scorecard_ingestion_manifest_v1`
- `accepted_report_count == 3`
- `rejected_report_count == 2`
- accepted reports 只能是 D01 formal、D02 formal、D03 formal 的 `report.json`
- smoke reports 必须被拒绝
- `cases_are_not_ingested == true`
- `details_are_not_ingested == true`

## Implementation Notes

后续实现时建议新增：

```text
src/eval/case_normalization.py
src/eval/reporting.py
src/eval/scorecard_ingestion.py
```

其中：

- `case_normalization.py` 负责旧 schema / G03 schema adapter。
- `reporting.py` 负责 manifest/report/metric row 统一写出。
- `scorecard_ingestion.py` 负责检查 report 是否能进入 G05 scorecard。

## 2026-06-15 Extension Reports

Additional formal aggregate reports:

```text
reports/experiments/aligned_router_ablation_v1/report.json
reports/experiments/aligned_runtime_retrieval_ablation_v1/report.json
reports/experiments/aligned_generation_model_compare_v1/report.json
```

These reports follow the same `eval_report_v1 -> scorecard_ingestion` boundary:

- `aligned_router_ablation_v1/report.json` is the formal D01 router backend ablation aggregate; per-variant reports are diagnostic.
- `aligned_runtime_retrieval_ablation_v1/report.json` is the formal D02 ablation aggregate; per-variant reports are diagnostic.
- `aligned_generation_model_compare_v1/report.json` is the formal D03 real-model comparison aggregate; per-model reports are diagnostic.
- Cases, predictions, details, and scores are still not direct G05 inputs.

Validation command:

```powershell
.venv_full_ml_cleanroom\Scripts\python.exe -m src.eval.scorecard_ingestion --reports reports/experiments/aligned_router_ablation_v1/report.json --output reports/experiments/aligned_router_ablation_ingestion_manifest_v1.yaml
.venv_full_ml_cleanroom\Scripts\python.exe -m src.eval.scorecard_ingestion --reports reports/experiments/aligned_runtime_retrieval_ablation_v1/report.json reports/experiments/aligned_generation_model_compare_v1/report.json --output reports/experiments/aligned_ablation_and_model_compare_ingestion_manifest_v1.yaml
.venv_full_ml_cleanroom\Scripts\python.exe -m src.eval.scorecard_ingestion --reports reports/experiments/aligned_runtime_retrieval_ablation_v1/report.json --output reports/experiments/aligned_runtime_retrieval_fixed_router_ingestion_manifest_v1.yaml
.venv_full_ml_cleanroom\Scripts\python.exe -m src.eval.scorecard_ingestion --reports reports/experiments/aligned_router_ablation_v1/report.json reports/experiments/aligned_runtime_retrieval_ablation_v1/report.json reports/experiments/aligned_generation_model_compare_v1/report.json --output reports/experiments/aligned_extension_ingestion_manifest_v1.yaml
```

Current validation result:

```text
aligned_runtime_retrieval_fixed_router_ingestion_manifest_v1.yaml:
  accepted_report_count: 1
  rejected_report_count: 0

aligned_extension_ingestion_manifest_v1.yaml:
  accepted_report_count: 3
  rejected_report_count: 0
```

For the router ablation manifest:

```text
accepted_report_count: 1
rejected_report_count: 0
```
