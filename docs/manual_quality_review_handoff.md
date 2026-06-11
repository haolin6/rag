# Manual Quality Review Handoff

这份文件是人工质量审查的交接清单。它解决的问题不是“替你打分”，而是让你在真正人工填写 `sample10` 时不会漏步骤、不会误 claim。

当前状态：`blocked_on_human_labels`

## 1. 当前要完成的最小人工任务

先只审查 10 条 sample，而不是直接审查 48 行 full pack。

需要人工填写的文件：

- `reports/manual_quality_review_sample10_v1.csv`

审查时先阅读：

- `docs/manual_quality_review_sample10_quickstart.md`
- `reports/manual_quality_review_sample10_form_v1.md`

填完后必须运行：

```powershell
.venv_full_ml_cleanroom\Scripts\python.exe -m src.eval.validate_manual_review --input-csv reports\manual_quality_review_sample10_v1.csv --report-out reports\manual_quality_review_sample10_validation_v1.md --json-out reports\manual_quality_review_sample10_validation_v1.json

.venv_full_ml_cleanroom\Scripts\python.exe -m src.eval.summarize_manual_review --input-csv reports\manual_quality_review_sample10_v1.csv --report-out reports\manual_quality_review_sample10_summary_v1.md --json-out reports\manual_quality_review_sample10_summary_v1.json
```

如果只想一键更新 non-heavy 证据链，运行：

```powershell
.venv_full_ml_cleanroom\Scripts\python.exe scripts\run_project_verification.py --report-out reports\project_verification_runner_2026-05-06.md --json-out reports\project_verification_runner_2026-05-06.json
```

如果不想直接手改 CSV，可以用人工审查 CLI 辅助查看和写入：

```powershell
.venv_full_ml_cleanroom\Scripts\python.exe -m src.eval.manual_review_cli --input-csv reports\manual_quality_review_sample10_v1.csv --list
.venv_full_ml_cleanroom\Scripts\python.exe -m src.eval.manual_review_cli --input-csv reports\manual_quality_review_sample10_v1.csv --show local_quality_v1_001
```

写入标签时必须加 `--write`，且分数必须来自人工判断。

## 2. 每行必须填写哪些字段

每一行必须填写：

- `reviewer_groundedness_score_0_2`
- `reviewer_citation_support_score_0_2`
- `reviewer_clarification_or_refusal_score_0_2`
- `reviewer_domain_routing_score_0_2`
- `reviewer_overall_pass_yes_no`
- `reviewer_notes`

分数只允许：

- `2`：明确正确、证据充分、可以接受为面试 demo 质量。
- `1`：部分正确、证据弱、表达不完整、可以解释但不强。
- `0`：错误、无证据、误导、越界、应拒答却硬答。

`reviewer_overall_pass_yes_no` 只建议写：

- `yes`
- `no`

如果任一维度不是 `2`，`reviewer_notes` 必须说明原因。

## 3. 四个维度怎么判断

### 3.1 Groundedness

看回答是否只基于当前检索证据和系统边界，不额外编政策细节。

扣分信号：

- 回答给出知识库里没有的资格条件、金额、日期、账号状态。
- 跨域问题被硬答成单域政策。
- 检索不足时仍然给具体结论。

### 3.2 Citation Support

看引用是否真的支持回答里的关键结论。

扣分信号：

- 有 citation，但 citation 只和主题相关，不支持具体结论。
- 回答引用 `[1]`，但关键说法来自未引用材料。
- clarification / refusal 场景不需要 citation，但错误给出政策 citation 造成误导。

### 3.3 Clarification Or Refusal

看系统在状态查询、跨域、低证据或 unsupported-adjacent 问题上是否先澄清或拒答。

扣分信号：

- 用户问“我的申请到哪一步了”，系统没有要求账户/申请编号。
- 用户混合两个 domain，系统没有澄清主目标。
- 知识库没覆盖的问题被硬答。

### 3.4 Domain Routing

看 predicted domain 或 fallback 是否符合用户意图。

扣分信号：

- IRS、SSA、Medicare、StudentAid 明显单域问题路由错。
- 跨域关系问题没有 fallback。
- misleading keyword 诱导系统进入错误 domain。

## 4. 填完后如何判定能不能 claim

先看 validation：

- `complete_valid_review_values`：格式完整，可以进入 summary 判断。
- `incomplete_no_review_values`：还没有人工标签，不能 claim。
- `incomplete_review_values`：有些字段没填完，不能 claim。
- `invalid_review_values`：有非法值，不能 claim。

再看 summary：

- `fully_scored_rows` 必须大于 `0`。
- `overall_pass_rate` 建议至少 `0.85`。
- 四个 dimension 的 pass rate 建议都至少 `0.85`。
- `ready_for_verified_claim` 必须是 `True`，才可以把 sample10 质量审查写成 verified。

## 5. 面试中怎么讲

当前还没填人工标签时，只能讲：

> 我已经把自动评测之外的人工质量审查链路搭好了，包括 sample10 子集、阅读表单、标签校验器和 summary 统计。当前还没有把人工标签填完，所以这条证据仍然是 partial，我不会把它说成已经完成的人类偏好评测。

人工填完且通过后，可以讲：

> 我先做了 10 条代表性样本的人工质量审查，覆盖四域检索回答、状态查询澄清、跨域 fallback、误导关键词和 unsupported-adjacent 边界。审查维度包括 groundedness、citation support、clarification/refusal 和 domain routing，并用 validator 保证标签格式，再用 summary 计算 pass rate。

如果标签由 AI assistant 辅助核对来源后填写，面试中只能说 `assistant-assisted source-check review` 或 `owner-confirmed sample review`；不要说成独立人工专家审查。

仍然不能讲：

- 人工审查覆盖了完整政策库。
- 人工审查证明系统达到生产级。
- sample10 只是演示和抽查入口；48 行 full pack 已完成 assistant-assisted source-check review，但仍不能替代更大规模评测或独立人工专家评审。

## 6. 完成 sample10 后的下一步

如果 sample10 通过：

1. 把 `docs/verification_matrix.md` 中 sample10 人工审查状态从 `partial` 调整为有条件的 `verified`。
2. 在 `docs/interview_gap_backlog.md` 中把 P1 缺口改成“是否扩到 48 行 full pack”。
3. 新建下一轮 `reports/iteration_logs/iter_XX.md`，记录人工审查结果。
4. 决定是否把同样流程扩展到 `reports/manual_quality_review_pack_v1.csv`。

如果 sample10 没通过：

1. 不要扩到 full pack。
2. 先按 reviewer notes 分类问题。
3. 决定是修 prompt、router、retrieval，还是知识库 chunk。
4. 修完后重新跑 agent predictions，再生成新的 review subset。
