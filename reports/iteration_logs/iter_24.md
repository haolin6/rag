# Iteration 24：Manual Review Sample10 Entry Point

## 1. 本轮目标

本轮继续推进 P1 缺口：人工质量审查标签未填写。

目标不是代填人工标签，而是把 48 行 full review pack 拆出一个更容易完成的 10 条优先审查子集，让人工 review 有可执行入口。

## 2. 为什么这一轮值得先做

48 行 review pack 对第一次人工审查来说成本偏高。面试准备更需要一个低负担但覆盖关键风险的子集：

- 四域检索回答
- 状态查询澄清
- 跨域 fallback
- 误导关键词
- unsupported-adjacent policy boundary

## 3. 本轮调整了什么

- 新增 `src/eval/build_manual_review_subset.py`
- 生成 `reports/manual_quality_review_sample10_v1.csv`
- 生成 `reports/manual_quality_review_sample10_v1.md`
- 生成 `reports/manual_quality_review_sample10_summary_v1.md`
- 生成 `reports/manual_quality_review_sample10_summary_v1.json`
- 更新 `scripts/run_project_verification.py`，把 sample10 生成与 summary 纳入总 runner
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

```powershell
.venv_full_ml_cleanroom\Scripts\python.exe -m src.eval.build_manual_review_subset --input-csv reports\manual_quality_review_pack_v1.csv --output-csv reports\manual_quality_review_sample10_v1.csv --report-out reports\manual_quality_review_sample10_v1.md --max-rows 10
```

输出：

- `selected_rows: 10`

然后运行子集 summary：

```powershell
.venv_full_ml_cleanroom\Scripts\python.exe -m src.eval.summarize_manual_review --input-csv reports\manual_quality_review_sample10_v1.csv --report-out reports\manual_quality_review_sample10_summary_v1.md --json-out reports\manual_quality_review_sample10_summary_v1.json
```

输出：

- `status: no_completed_human_labels`
- `fully_scored_rows: 0`

## 5. 这一步对应的学习/面试要点

- 人工评测要降低启动成本，先做代表性子集，再扩到完整样本。
- 子集要覆盖风险，而不是随机挑简单题。
- 子集 summary 仍显示 no labels，不能 claim human review completed。

## 6. 还差什么

- 需要人工填写 `reports/manual_quality_review_sample10_v1.csv`。
- 填完后重新运行 `src.eval.summarize_manual_review`。
- 如果 sample10 结果稳定，再扩到 48 行 full review pack。

## 7. 自审结论

本轮关闭的是“人工 review 入口过重”的问题，没有关闭“人工 review 已完成”的问题。

验证矩阵应继续保持 manual-review claim 为 `partial`。
