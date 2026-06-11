# Iteration 26：Manual Review Label Validator

## 1. 本轮目标

本轮继续推进 P1 缺口：人工质量审查标签未填写。

目标不是填写人工标签，而是补一个校验器，检查 sample10 CSV 中 reviewer 字段是否完整、分数是否合法、overall 是否符合 `yes/no` 约定，并生成待办报告。

## 2. 为什么这一轮值得先做

上轮已经生成 reading-first review form，但人工填写 CSV 后仍可能出现这些问题：

- 分数漏填
- 分数填成 `3`、`2.0` 或其他非法值
- `reviewer_overall_pass_yes_no` 写成不一致格式
- 非满分样本没有 notes

如果没有校验器，summary 只能给出 pass rate，不能清楚指出哪些行还不具备 claim 条件。

## 3. 本轮调整了什么

- 新增 `src/eval/validate_manual_review.py`
- 生成 `reports/manual_quality_review_sample10_validation_v1.md`
- 生成 `reports/manual_quality_review_sample10_validation_v1.json`
- 更新 `scripts/run_project_verification.py`，把 sample10 validation 纳入项目级 non-heavy verification runner
- 更新 `docs/manual_quality_review_protocol.md`
- 更新 `docs/verification_matrix.md`
- 更新 `docs/interview_gap_backlog.md`
- 更新 `docs/project_handbook.md`
- 更新 `docs/project_completion_audit.md`
- 更新 `README.md`
- 更新 `reports/interview/README.md`

## 4. 运行命令

```powershell
.venv_full_ml_cleanroom\Scripts\python.exe -m src.eval.validate_manual_review --input-csv reports\manual_quality_review_sample10_v1.csv --report-out reports\manual_quality_review_sample10_validation_v1.md --json-out reports\manual_quality_review_sample10_validation_v1.json
```

输出：

- `status: incomplete_no_review_values`
- `fully_valid_rows: 0`
- `rows_with_invalid_values: 0`

## 5. 这一步对应的学习/面试要点

- 人工评测不只是“有人看过”，还需要格式 gate，确保后续 pass rate 计算可信。
- `validation` 和 `summary` 职责不同：validation 管字段完整性和格式，summary 管人工分数的聚合指标。
- 当前 validation 是 `incomplete_no_review_values`，这正好证明项目没有把空人工标签包装成已完成评测。

## 6. 还差什么

- 仍需要人工阅读 `reports/manual_quality_review_sample10_form_v1.md`。
- 仍需要人工填写 `reports/manual_quality_review_sample10_v1.csv`。
- 填写后需要重新运行 `src.eval.validate_manual_review` 和 `src.eval.summarize_manual_review`。
- 只有 validation 变成 `complete_valid_review_values` 且 summary pass rate 达标后，才能把 sample10 人工质量审查从 `partial` 提升为 `verified`。

## 7. 自审结论

本轮关闭的是“人工标签填完后缺少格式校验”的问题。

本轮没有关闭“人工 review 已完成”的问题。当前 validation 显示 `incomplete_no_review_values`，summary 显示 `fully_scored_rows = 0`，因此验证矩阵必须继续保持 manual-review claim 为 `partial`。
