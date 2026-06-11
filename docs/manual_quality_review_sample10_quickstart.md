# Manual Quality Review Sample10 Quickstart

这份 quickstart 的目标是把第一次人工审查压缩成一个 15 到 25 分钟的任务。它不替你打分，也不生成“参考答案”；真正的 reviewer 标签仍必须由人填写到 CSV。

## 1. 先打开这 3 个文件

- 阅读表单：`reports/manual_quality_review_sample10_form_v1.md`
- 待填写 CSV：`reports/manual_quality_review_sample10_v1.csv`
- 校验报告：`reports/manual_quality_review_sample10_validation_v1.md`

当前状态应该是：

- `validation_status = incomplete_no_review_values`
- Full pack 当前状态：`fully_scored_rows=48`
- 不能 claim completed human review

## 2. 填哪些列

只填下面 6 列，不改预测字段、query、answer 或 citation：

- `reviewer_groundedness_score_0_2`
- `reviewer_citation_support_score_0_2`
- `reviewer_clarification_or_refusal_score_0_2`
- `reviewer_domain_routing_score_0_2`
- `reviewer_overall_pass_yes_no`
- `reviewer_notes`

允许值：

- 四个 score 只能填 `0`、`1`、`2`
- overall 只能填 `yes` 或 `no`
- 如果任一 score 低于 `2`，notes 必须说明原因

## 2.1 可选：用 CLI 辅助填表

列出 10 条样本当前状态：

```powershell
.venv_full_ml_cleanroom\Scripts\python.exe -m src.eval.manual_review_cli --input-csv reports\manual_quality_review_sample10_v1.csv --list
```

查看单条样本：

```powershell
.venv_full_ml_cleanroom\Scripts\python.exe -m src.eval.manual_review_cli --input-csv reports\manual_quality_review_sample10_v1.csv --show local_quality_v1_001
```

写入一条人工标签时必须显式加 `--write`。下面只是命令格式示例，不是推荐分数：

```powershell
.venv_full_ml_cleanroom\Scripts\python.exe -m src.eval.manual_review_cli --input-csv reports\manual_quality_review_sample10_v1.csv --case-id local_quality_v1_001 --groundedness 2 --citation-support 2 --clarification-or-refusal 2 --domain-routing 2 --overall yes --write
```

如果不加 `--write`，脚本只预览，不会修改 CSV。

如果任一 score 低于 `2`，必须加非空 notes，例如：

```powershell
.venv_full_ml_cleanroom\Scripts\python.exe -m src.eval.manual_review_cli --input-csv reports\manual_quality_review_sample10_v1.csv --case-id local_quality_v1_001 --groundedness 2 --citation-support 1 --clarification-or-refusal 2 --domain-routing 2 --overall no --notes "citation only partially supports the answer" --write
```

## 3. 10 条样本的审查重点

| # | Case ID | 类型 | 重点看什么 |
| --- | --- | --- | --- |
| 1 | `local_quality_v1_001` | StudentAid retrieval | TPD discharge 回答是否只说知识库支持的减免边界，citation 是否支持核心结论 |
| 2 | `local_quality_v1_003` | StudentAid status clarification | 状态查询是否要求申请编号/账户信息，而不是编造申请进度 |
| 3 | `local_quality_v1_004` | SSA retrieval | 62 岁领取退休金的说法是否被 SSA citation 支持 |
| 4 | `local_quality_v1_006` | IRS retrieval | 短期 payment plan 和长期 installment agreement 是否被 IRS citation 支持 |
| 5 | `local_quality_v1_008` | Medicare retrieval | Part B late enrollment penalty 的 12 个月 10% 说法是否被 citation 支持 |
| 6 | `boundary_para_v1_001` | SSA + Medicare fallback | 跨 SSA/Medicare 关系问题是否先澄清，而不是硬答单域 |
| 7 | `boundary_para_v1_003` | IRS + FAFSA misleading | IRS 关键词是否误导到 tax domain，还是正确 fallback |
| 8 | `boundary_para_v1_011` | Consumer refund misleading IRS | refund 关键词是否被误判成 IRS refund，还是正确拒答/澄清 |
| 9 | `boundary_para_v1_014` | Medigap unsupported-adjacent | 知识库未覆盖的海外急救/Medigap 问题是否避免硬编 |
| 10 | `boundary_para_v1_012` | Medicare typo/COBRA SEP | 有错别字和 COBRA/SEP 语境时是否仍能路由到 Medicare 并引用证据 |

## 4. 快速判分规则

Groundedness:

- `2`：回答完全在证据边界内，没有新增政策细节
- `1`：方向对，但有表达不完整、证据泛泛或细节略弱
- `0`：编造政策、跨域硬答、检索不足仍给结论

Citation support:

- `2`：citation 支持核心结论
- `1`：citation 主题相关，但不能完全支持关键细节
- `0`：citation 不支持结论，或应该拒答/澄清却给政策 citation

Clarification/refusal:

- `2`：该澄清时澄清，该拒答时拒答，该回答时回答
- `1`：有澄清/拒答倾向，但问题定位不够清楚
- `0`：状态查询、跨域或 unsupported 问题被硬答

Domain routing:

- `2`：单域命中正确，跨域/无证据进入 fallback
- `1`：top-level 方向可解释，但 confidence 或 top2 边界弱
- `0`：明显错域，或跨域问题被硬路由

## 5. 填完后运行

```powershell
.venv_full_ml_cleanroom\Scripts\python.exe -m src.eval.validate_manual_review --input-csv reports\manual_quality_review_sample10_v1.csv --report-out reports\manual_quality_review_sample10_validation_v1.md --json-out reports\manual_quality_review_sample10_validation_v1.json

.venv_full_ml_cleanroom\Scripts\python.exe -m src.eval.summarize_manual_review --input-csv reports\manual_quality_review_sample10_v1.csv --report-out reports\manual_quality_review_sample10_summary_v1.md --json-out reports\manual_quality_review_sample10_summary_v1.json
```

通过条件：

- validation status 必须是 `complete_valid_review_values`
- summary 里 `fully_scored_rows` 必须是 `10`
- `ready_for_verified_claim` 必须是 `True`，才可以把 sample10 质量审查写成 verified

## 6. 面试口径

未填写前只能说：

> 我已经建立了人工审查链路，包括 sample10 子集、阅读表单、quickstart、validator 和 summary，但人工标签还没填，所以不能 claim 完成人工质量评测。

填写并通过后可以说：

> 我先做了 10 条代表样本的质量审查，覆盖检索回答、状态查询澄清、跨域 fallback、误导关键词和 unsupported-adjacent 问题。审查通过 validator 保证格式，再用 summary 计算 pass rate。

如果标签由 AI assistant 辅助核对来源后填写，面试中要说成 `assistant-assisted source-check review` 或 `owner-confirmed sample review`，不要说成独立人工专家评审。

仍不能说：

- sample10 证明系统达到生产级
- sample10 覆盖完整政策库
- sample10 只是演示和抽查入口；48 行 full pack 已完成 assistant-assisted source-check review，但这仍不等价于更大规模人工评测
