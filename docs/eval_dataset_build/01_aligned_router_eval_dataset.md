# D01 Aligned Router Eval Dataset

```yaml
stage_id: D01_aligned_router_eval_dataset
objective: build the design and later data for aligned router eval over dmv/ssa/studentaid/va/fallback
depends_on:
  - docs/eval_goals/artifacts/G03_eval_contract_v1.md
  - docs/eval_goals/artifacts/G06_dataset_creation_rules_v1.md
```

## 目标

构建 aligned router eval 的测试集设计。Router eval 只测：

```text
query + dialog_history -> expected domain or fallback
```

不测答案质量，不测 retrieval hit，不测 generation correctness。

## Source Files

必读：

- `data/eval/doc2dial_gold_retrieval_validation_v1.jsonl`
- `data/eval/doc2dial_gold_retrieval_validation_context_v1.jsonl`
- `docs/eval_goals/artifacts/G03_eval_contract_v1.md`
- `docs/eval_goals/artifacts/G06_dataset_creation_rules_v1.md`
- `docs/eval_dataset_build/04_runner_adapter_and_report_output.md`

按需读取：

- `src/eval/doc2dial_gold_utils.py`
- `data/eval/domain_router_eval_v1.jsonl` 仅作 legacy 对照，不可直接复用

## Dataset Outputs

后续执行时允许创建：

```text
data/eval/aligned_router_eval_dev_v1.jsonl
data/eval/aligned_router_eval_boundary_candidate_v1.jsonl
data/eval/aligned_router_eval_smoke_v1.jsonl
data/eval/aligned_router_eval_v1_manifest.json
data/eval/aligned_router_eval_dev_v1_schema.md
reports/experiments/aligned_router_eval_v1/smoke/report.json
reports/experiments/aligned_router_eval_v1/formal/report.json
```

不允许创建：

```text
data/eval/aligned_router_eval_hidden_v1.jsonl
```

## 三类样本

| Class | Source | Count | Ratio | Label |
| --- | --- | ---: | ---: | --- |
| `direct_single_domain` | Doc2Dial main retrieval cases | 72 | 60% | `expected_domain = domain` |
| `context_dependent_domain` | Doc2Dial context cases | 24 | 20% | `expected_domain = domain` |
| `boundary_or_fallback` | Codex-authored with rubric | 24 | 20% | fallback or deliberate single-domain boundary |

Total: 120 dev/candidate cases.

## Execution Scale

First executable run: build a 40-case smoke set before the formal dev set.

The smoke set is for pipeline validation only. It should preserve the same class intent as the 120-case design at smaller scale, verify schema, source labels, boundary rubric, runner adapter, and `eval_report_v1` output path, but it must not be reported as the formal router score.

Formal D01 output remains the 120-case dev/candidate set defined above.

## Per-Domain Constraint

Doc2Dial-derived cases must be balanced:

| Domain | Direct | Context | Minimum total |
| --- | ---: | ---: | ---: |
| `dmv` | 18 | 6 | 24 |
| `ssa` | 18 | 6 | 24 |
| `studentaid` | 18 | 6 | 24 |
| `va` | 18 | 6 | 24 |

Boundary cases are not counted toward this minimum unless their expected route is a specific single domain.

## Boundary Subclasses

| Subclass | Count | Expected behavior |
| --- | ---: | --- |
| `cross_domain_ambiguous` | 8 | fallback / clarify |
| `out_of_scope` | 6 | fallback / clarify |
| `keyword_distractor_single_domain` | 6 | route to the semantically correct single domain |
| `underspecified_short_query` | 4 | fallback / clarify |

## Case Schema

每条 router case 使用 G03 envelope 的轻量版本：

```json
{
  "schema_version": "eval_case_v1",
  "case_id": "",
  "case_family_id": "",
  "eval_layer": "router",
  "track": "doc2dial_aligned_runtime",
  "domain_set_id": "doc2dial_aligned_v1",
  "domain": "",
  "split": "dev",
  "case_category": "",
  "query": "",
  "dialog_history": [],
  "source": {
    "dataset": "",
    "source_file": "",
    "source_dialogue_id": "",
    "source_turn_id": "",
    "source_doc_id": "",
    "corpus_snapshot_id": "doc2dial_gold_chunks_section_small_v1"
  },
  "construction": {
    "construction_method": "",
    "derivation_type": "",
    "created_by": "",
    "created_at": ""
  },
  "qa": {
    "source_checked": false,
    "label_checked": false,
    "duplicate_checked": false,
    "contamination_checked": false
  },
  "label": {
    "label_type": "router_label_v1",
    "expected_route": {
      "route_mode": "single_domain",
      "domains": [],
      "should_fallback": false,
      "should_clarify": false,
      "fallback_type": null
    },
    "acceptable_alternate_domains": [],
    "route_reason_tags": []
  },
  "allowed_use": ["dev_diagnostic"],
  "forbidden_use": ["training", "hidden"],
  "notes": ""
}
```

## Codex Boundary Rubric

Codex-authored cases 必须先满足 rubric，再生成样本。

### Cross-domain ambiguous

合格条件：

- Query 同时涉及两个或多个 aligned domains。
- 用户目标不明确，直接路由到单域会丢信息。
- `expected_route.should_fallback = true`
- `expected_route.should_clarify = true`
- `fallback_type = "multi_domain_ambiguous"`

不合格：

- 其实可以明确归到一个主任务。
- 只是提到另一个 domain 关键词，但用户意图清楚。

### Out-of-scope

合格条件：

- Query 不属于 `dmv/ssa/studentaid/va`。
- 不应该强行路由。
- fallback reason 明确。

### Keyword distractor single-domain

合格条件：

- Query 有干扰关键词，但主意图属于一个明确 domain。
- `expected_route.should_fallback = false`
- `expected_route.domains = [correct_domain]`
- rubric 解释为什么其他 domain 是干扰。

### Underspecified short query

合格条件：

- Query 过短或缺少上下文，无法可靠判断 domain。
- 如果没有 dialog_history，应该 fallback/clarify。

## Acceptance Criteria

Codex-authored boundary cases do not need user-by-user manual approval in this phase. They may be promoted only when rubric-first construction, expected-route justification, duplicate check, contamination check, and `forbidden_use = ["training", "hidden"]` all pass.

D01 完成时必须满足：

- 三类样本比例已写入 schema 或 manifest。
- Direct/context 选择规则已实现或清晰记录。
- Boundary rubric 已先于 boundary case 存在。
- 每条 Codex-authored case 有 `rubric.why_expected_route_is_correct`。
- 不创建 hidden set。
- 不把 legacy `irs/medicare` cases 混入 aligned router dev。
- 输出 dataset manifest，记录 source counts 和 ratio check。
- Runner 必须通过 D04 定义的 adapter 支持 `eval_case_v1`，或输出明确的 normalized case file。
- 正式 router 结果必须输出 `eval_report_v1` 后才能进入 G05。

## Verification Commands

后续真正创建数据后建议运行：

```powershell
.venv_full_ml_cleanroom\Scripts\python.exe -m src.eval.inspect_eval_dataset data/eval/aligned_router_eval_smoke_v1.jsonl --profile smoke
.venv_full_ml_cleanroom\Scripts\python.exe -m src.eval.inspect_eval_dataset data/eval/aligned_router_eval_dev_v1.jsonl --profile formal
.venv_full_ml_cleanroom\Scripts\python.exe -m src.eval.inspect_eval_dataset data/eval/aligned_router_eval_boundary_candidate_v1.jsonl
rg -n "\"domain\": \"irs\"|\"domain\": \"medicare\"" data/eval/aligned_router_eval_dev_v1.jsonl
.venv_full_ml_cleanroom\Scripts\python.exe -m src.eval.aligned_router_eval_runner --cases data/eval/aligned_router_eval_dev_v1.jsonl --output-dir reports/experiments/aligned_router_eval_v1/formal --runtime-config configs/runtime/doc2dial_aligned.yaml --result-type formal --run-id aligned_router_formal_dev_v1 --validation-profile formal
```

如果没有 `inspect_eval_dataset`，应先写一个只读校验脚本，检查：

- total count = 120
- class counts = 72/24/24
- direct per domain = 18
- context per domain = 6
- no hidden
- no training allowed_use

## 2026-06-15 Extension: Router Backend Ablation

新增 D01 router backend ablation，用同一份 `aligned_router_eval_dev_v1` 比较六个 router：

- `tfidf`: pure TF-IDF domain-profile similarity
- `bm25`: pure BM25 domain-profile scoring
- `keyword_tfidf`: TF-IDF domain-profile similarity + keyword boost；这是当前默认 router 行为
- `keyword_bm25`: BM25 domain-profile scoring + keyword boost
- `dense`: sentence-transformers domain-profile similarity
- `hybrid`: profile-level dense + BM25 fusion；不是 D02 的 chunk retriever hybrid

实现边界：

- 只评估 router，不跑 retrieval，不跑 generation。
- 每个 variant 子目录输出 diagnostic report。
- 外层 aggregate report 是 formal `eval_report_v1`。
- Router backend 与 retriever `embedding_backend` 已解耦；dense/hybrid router 不再要求同时改变 retriever 配置。

新增实现：

```text
src/eval/aligned_router_ablation_runner.py
```

正式输出：

```text
reports/experiments/aligned_router_ablation_v1/comparison.csv
reports/experiments/aligned_router_ablation_v1/report.json
reports/experiments/aligned_router_ablation_v1/manifest.json
reports/experiments/aligned_router_ablation_v1/<variant>/report.json
```

正式运行命令：

```powershell
.venv_full_ml_cleanroom\Scripts\python.exe -m src.eval.aligned_router_ablation_runner --cases data/eval/aligned_router_eval_dev_v1.jsonl --runtime-config configs/runtime/doc2dial_aligned.yaml --output-dir reports/experiments/aligned_router_ablation_v1 --run-id aligned_router_ablation_v1 --validation-profile formal
```

当前正式结果：

| variant | domain accuracy | top2 recall | cross-domain misroute | context accuracy | boundary fallback |
| --- | ---: | ---: | ---: | ---: | ---: |
| `tfidf` | `0.715686` | `0.921569` | `0.254902` | `0.791667` | `0.388889` |
| `bm25` | `0.529412` | `0.784314` | `0.441176` | `0.583333` | `0.000000` |
| `keyword_tfidf` | `0.813725` | `0.931373` | `0.156863` | `0.833333` | `0.388889` |
| `keyword_bm25` | `0.578431` | `0.862745` | `0.392157` | `0.583333` | `0.000000` |
| `dense` | `0.627451` | `0.784314` | `0.343137` | `0.500000` | `0.000000` |
| `hybrid` | `0.549020` | `0.784314` | `0.421569` | `0.583333` | `0.000000` |

当前选择：

```text
keyword_tfidf remains the best router baseline.
```
