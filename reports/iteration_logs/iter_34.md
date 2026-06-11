# Iteration 34: Manual Review Sample10 Quickstart

## 本轮目标

本轮选择 P1 缺口：人工质量审查标签未填写。

这个缺口不能由代码或模型自动关闭，因为 reviewer 标签必须由人判断。能做的最小有效改进是降低人工审查成本，让第一次 sample10 review 更容易启动、更少漏填、更容易复算。

## 这一步改了什么

- 新增 `docs/manual_quality_review_sample10_quickstart.md`。
- quickstart 把 10 条 sample10 样本压缩成一页审查顺序、关注点、判分规则和复算命令。
- 更新 `docs/manual_quality_review_handoff.md`，把 quickstart 加入人工审查入口。
- 更新 `scripts/run_project_verification.py`，把 quickstart 纳入 artifact check。
- 更新 `docs/interview_gap_backlog.md` 和 `docs/verification_matrix.md`，记录 quickstart 已建立，但人工标签仍未填写。
- 更新 `docs/project_handbook.md`，把 sample10 人工审查链路描述补全为 quickstart + form + validator + summary。

## 验证

运行编译检查：

```powershell
C:\Users\haolin6\anaconda3\envs\minimind\python.exe -m compileall scripts\run_project_verification.py src\eval
```

结果：

- `scripts/run_project_verification.py` 编译通过。
- `src\eval` 编译检查通过。

重新运行 sample10 validator 和 summarizer：

```powershell
.venv_full_ml_cleanroom\Scripts\python.exe -m src.eval.validate_manual_review --input-csv reports\manual_quality_review_sample10_v1.csv --report-out reports\manual_quality_review_sample10_validation_v1.md --json-out reports\manual_quality_review_sample10_validation_v1.json
.venv_full_ml_cleanroom\Scripts\python.exe -m src.eval.summarize_manual_review --input-csv reports\manual_quality_review_sample10_v1.csv --report-out reports\manual_quality_review_sample10_summary_v1.md --json-out reports\manual_quality_review_sample10_summary_v1.json
```

结果：

- validation status: `incomplete_no_review_values`
- fully valid rows: `0`
- rows with invalid values: `0`
- summary status: `no_completed_human_labels`
- fully scored rows: `0`

## 距离面试要求还差什么

- 仍需要人阅读 `docs/manual_quality_review_sample10_quickstart.md` 和 `reports/manual_quality_review_sample10_form_v1.md`。
- 仍需要人填写 `reports/manual_quality_review_sample10_v1.csv` 的 reviewer columns。
- 填完后必须重新运行 validator 和 summarizer。
- dedicated `llamafactory-train` clean-room CUDA 复现仍未完成。
- 跨机器 conda/CUDA 复现仍未验证。

## 面试要点

当前只能讲：

> 我已经建立了人工审查链路，包括 sample10 子集、quickstart、阅读表单、validator 和 summary，但人工标签还没填，所以不能 claim 完成人工质量评测。

不能讲：

- sample10 人工审查已完成。
- human preference evaluation 已完成。
- sample10 证明系统达到生产级。

## 自审结论

本轮没有关闭 P1 人工审查缺口，只是把 blocker 从“流程不够清晰”收敛成“需要人填写标签”。这是有效推进，但不能把 sample10 状态从 partial 改成 verified。
