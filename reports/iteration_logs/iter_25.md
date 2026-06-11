# Iteration 25：Manual Review Sample10 Form

## 1. 本轮目标

本轮继续推进 P1 缺口：人工质量审查标签未填写。

目标不是替代人工 review，而是把 sample10 CSV 转成更适合阅读的 Markdown form，让人工审查能直接看到 query、answer、citation、routing 和 expected behavior，再回填 CSV。

## 2. 为什么这一轮值得先做

上轮已经把 48 行 full review pack 降到 10 行 sample10，但 CSV 仍然不适合逐条阅读、判断 citation support 和写 notes。

如果人工审查入口太难用，`fully_scored_rows = 0` 这个缺口会继续卡住。相比继续扩功能，这一轮更值得降低人工评测摩擦。

## 3. 本轮调整了什么

- 新增 `src/eval/build_manual_review_form.py`
- 生成 `reports/manual_quality_review_sample10_form_v1.md`
- 更新 `scripts/run_project_verification.py`，把 sample10 form 纳入项目级 non-heavy verification runner
- 重新生成 `reports/project_verification_runner_2026-05-05.md`
- 重新生成 `reports/project_verification_runner_2026-05-05.json`
- 更新 `docs/manual_quality_review_protocol.md`
- 更新 `docs/verification_matrix.md`
- 更新 `docs/interview_gap_backlog.md`
- 更新 `docs/project_handbook.md`
- 更新 `docs/project_completion_audit.md`
- 更新 `README.md`
- 更新 `reports/interview/README.md`

## 4. 运行命令

生成 review form：

```powershell
.venv_full_ml_cleanroom\Scripts\python.exe -m src.eval.build_manual_review_form --input-csv reports\manual_quality_review_sample10_v1.csv --report-out reports\manual_quality_review_sample10_form_v1.md
```

输出：

- `cases: 10`
- `wrote review form to reports\manual_quality_review_sample10_form_v1.md`

项目级验证：

```powershell
.venv_full_ml_cleanroom\Scripts\python.exe scripts\run_project_verification.py --report-out reports\project_verification_runner_2026-05-05.md --json-out reports\project_verification_runner_2026-05-05.json
```

输出：

- `overall_status: passed`
- `manual_review_sample10_form_exists: True`
- `manual_review_sample10_fully_scored_rows: 0`

## 5. 这一步对应的学习/面试要点

- 自动评测和人工评测之间需要一个可执行的审查界面，否则人工 gate 很容易只停留在口头计划。
- 审查表单只能证明“可以开始审查”，不能证明“审查已经完成”。
- 面试里可以讲：我把自动 eval 失败边界进一步转成了人工 review protocol、sample subset、summary script 和 reading form，形成了从机器指标到人工质量判断的证据链。

## 6. 还差什么

- 仍需要人工阅读 `reports/manual_quality_review_sample10_form_v1.md`。
- 仍需要人工填写 `reports/manual_quality_review_sample10_v1.csv`。
- 填写后仍需要重新运行 `src.eval.summarize_manual_review`。
- 在 sample10 有稳定结果之前，不能 claim 已完成人工质量审查。
- 在 sample10 稳定之后，仍需要决定是否扩到 48 行 full review pack。

## 7. 自审结论

本轮关闭的是“sample10 不够适合人工阅读”的问题。

本轮没有关闭“人工 review 已完成”的问题。验证矩阵应继续把 manual-review claim 标成 `partial`，因为 `fully_scored_rows` 仍然是 `0`。
