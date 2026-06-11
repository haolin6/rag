# Iteration 36: Manual Review CLI Helper

## 本轮目标

继续推进 P1 缺口：人工质量审查标签未填写。

这一步仍不替人打分，也不自动生成标签。目标是提供一个安全的 CLI 辅助入口，减少直接编辑 CSV 时的格式错误和漏填风险。

## 这一步改了什么

- 新增 `src/eval/manual_review_cli.py`。
- 支持 `--list` 查看 10 条 sample10 的填写状态。
- 支持 `--show CASE_ID` 查看单条 query、answer、citation、expected/predicted routing。
- 支持显式 `--write` 写入人提供的 0/1/2 与 yes/no 标签。
- 不加 `--write` 时只 preview，不修改 CSV。
- 如果任一 score 低于 `2` 且没有 notes，会给出简洁错误，避免低分无原因。
- 更新 `docs/manual_quality_review_sample10_quickstart.md` 和 `docs/manual_quality_review_handoff.md`。
- 更新 `docs/verification_matrix.md`、`docs/interview_gap_backlog.md`、`docs/project_handbook.md`、`docs/project_completion_audit.md`。
- 更新 `scripts/run_project_verification.py`，把 CLI 文件和 `--list` dry-run 纳入项目级验证。

## 验证

编译检查：

```powershell
.venv_full_ml_cleanroom\Scripts\python.exe -m compileall src\eval\manual_review_cli.py scripts\run_project_verification.py
```

CLI list：

```powershell
.venv_full_ml_cleanroom\Scripts\python.exe -m src.eval.manual_review_cli --input-csv reports\manual_quality_review_sample10_v1.csv --list
```

结果：10 条 case 均显示 `not_filled`。

CLI show：

```powershell
.venv_full_ml_cleanroom\Scripts\python.exe -m src.eval.manual_review_cli --input-csv reports\manual_quality_review_sample10_v1.csv --show local_quality_v1_001
```

结果：能显示 query、answer、citations 和 reviewer fields。

Preview safety：

```powershell
.venv_full_ml_cleanroom\Scripts\python.exe -m src.eval.manual_review_cli --input-csv reports\manual_quality_review_sample10_v1.csv --case-id local_quality_v1_001 --groundedness 2 --citation-support 2 --clarification-or-refusal 2 --domain-routing 2 --overall yes
```

结果：提示 `preview only; rerun with --write to save this update`，CSV 未被修改。

低分无 notes：

```powershell
.venv_full_ml_cleanroom\Scripts\python.exe -m src.eval.manual_review_cli --input-csv reports\manual_quality_review_sample10_v1.csv --case-id local_quality_v1_001 --groundedness 2 --citation-support 1 --clarification-or-refusal 2 --domain-routing 2 --overall no
```

结果：`invalid reviewer input: notes are required when any score is lower than 2.`

## 距离面试要求还差什么

- 人工 review 标签仍未填写。
- sample10 validator 仍会显示 `incomplete_no_review_values`。
- sample10 summary 仍会显示 `fully_scored_rows = 0`。
- dedicated `llamafactory-train` clean-room CUDA 复现仍未完成。

## 面试要点

可以讲：

> 我已经把人工审查链路做成了可执行工作流：quickstart 负责读法，CLI 负责安全填表，validator 负责格式，summary 负责 pass rate。

不能讲：

- 人工质量审查已经完成。
- CLI 生成了人工标签。
- sample10 已经证明系统达到生产级。

## 自审结论

本轮降低了人工审查的操作成本，但没有关闭人工审查缺口。最终仍需要人逐条判断并用 `--write` 写入 reviewer labels。
