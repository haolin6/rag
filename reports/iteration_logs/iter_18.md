# Iteration 18：Manual Review Summary 脚本

## 1. 本轮目标

本轮继续推进人工质量审查缺口，但不填写 reviewer 字段，不伪造人工评测。

目标是补齐人工 reviewer 填完 CSV 之后的 pass-rate 计算脚本，并在当前空标签状态下生成明确的 no-labels 报告。

## 2. 为什么这一轮值得先做

上一轮已经建立了 48 行 `manual_quality_review_pack_v1.csv`，但如果没有汇总脚本，后续人工填写之后仍然需要手工统计 pass rate，容易出现口径不一致。

这一步把人工审查链路固定为：

`review pack -> human reviewer fields -> summary script -> pass-rate report -> verification matrix`

## 3. 本轮调整了什么

- 新增 `src/eval/summarize_manual_review.py`
- 生成 `reports/manual_quality_review_summary_v1.md`
- 生成 `reports/manual_quality_review_summary_v1.json`
- 更新 `docs/manual_quality_review_protocol.md`
- 更新 `docs/verification_matrix.md`
- 更新 `docs/interview_gap_backlog.md`
- 更新 `docs/project_handbook.md`
- 更新 `README.md`
- 更新 `reports/interview/README.md`

## 4. 运行命令

```powershell
.venv_full_ml_cleanroom\Scripts\python.exe -m src.eval.summarize_manual_review --input-csv reports\manual_quality_review_pack_v1.csv --report-out reports\manual_quality_review_summary_v1.md --json-out reports\manual_quality_review_summary_v1.json
```

输出：

- `status: no_completed_human_labels`
- `fully_scored_rows: 0`
- `wrote markdown report to reports\manual_quality_review_summary_v1.md`
- `wrote json report to reports\manual_quality_review_summary_v1.json`

## 5. 这一步对应的学习/面试要点

- 人工评测也要有可复现的统计脚本，不能 reviewer 填完后手工口算。
- 当前输出 `no_completed_human_labels` 是正确状态，不是失败。
- 只有 reviewer 字段被真实人工填写，并且 summary 达到 gate，才能把 human-review claim 升级为 `verified`。

## 6. 还差什么

- 仍需要真实人工填写 `reports/manual_quality_review_pack_v1.csv`。
- 仍需要重新运行 summarizer 并得到非零 `fully_scored_rows`。
- 仍需要根据人工结果更新验证矩阵、Q&A 和简历材料。

## 7. 自审结论

本轮提高了人工审查链路的可追溯性，但没有完成真正的人工审查。

验证矩阵必须继续保持 `partial`，因为当前 summary 明确显示 `fully_scored_rows = 0`。
