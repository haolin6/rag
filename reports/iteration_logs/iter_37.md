# Iteration 37 - Sample10 Assisted Review Gate And Verifier Fix

Report date: 2026-05-08

## 1. 本轮目标

关闭 sample10 reviewer 字段长期为空的问题，并修复两个会破坏证据可追溯性的流程缺陷：

- `build_manual_review_subset` 重新生成 sample10 时会覆盖已填写 reviewer 字段。
- `run_project_verification.py` 把 GPU smoke 当成当天必须存在的轻量产物，导致复用历史 GPU smoke 证据时总体验证失败。

## 2. 这一步改了什么

- 填写了 `reports/manual_quality_review_sample10_v1.csv` 的 10 条 review values。
- 对 `boundary_para_v1_011` 扣 `clarification_or_refusal = 1`：系统避免了 IRS 误路由，但更好回答应明确指出支付宝商家退款更像四域外 consumer issue。
- 对 `boundary_para_v1_012` 扣 `groundedness = 1`：COBRA SEP 核心回答有证据，但额外加入 Part B penalty 句子，对 Part D plan-change 问题偏题。
- 修改 `src/eval/build_manual_review_subset.py`：如果输出 CSV 已存在，按 `case_id` 保留 reviewer 字段，避免 verifier 重建 sample10 时抹掉标签。
- 修改 `scripts/run_project_verification.py`：GPU smoke 证据改为加载最新已有 `reports/llamafactory_gpu_smoke_*.json/md`，不再强制当天重跑 heavy smoke。
- 修改 `src/eval/summarize_manual_review.py` 和 `src/eval/validate_manual_review.py`：报告口径从自动暗示 human-review claim 调整为 review-value gate，并明确独立人工专家审查需要 reviewer provenance。
- 同步更新 `docs/project_handbook.md`、`docs/verification_matrix.md`、`docs/interview_gap_backlog.md`、`docs/project_completion_audit.md`、`docs/manual_quality_review_sample10_quickstart.md`、`docs/manual_quality_review_handoff.md` 和面试材料。

## 3. 验证结果

运行命令：

```powershell
.venv_full_ml_cleanroom\Scripts\python.exe -m src.eval.validate_manual_review --input-csv reports\manual_quality_review_sample10_v1.csv --report-out reports\manual_quality_review_sample10_validation_v1.md --json-out reports\manual_quality_review_sample10_validation_v1.json

.venv_full_ml_cleanroom\Scripts\python.exe -m src.eval.summarize_manual_review --input-csv reports\manual_quality_review_sample10_v1.csv --report-out reports\manual_quality_review_sample10_summary_v1.md --json-out reports\manual_quality_review_sample10_summary_v1.json

.venv_full_ml_cleanroom\Scripts\python.exe scripts\run_project_verification.py
```

结果：

- `reports/manual_quality_review_sample10_validation_v1.md`: `complete_valid_review_values`, `fully_valid_rows = 10`
- `reports/manual_quality_review_sample10_summary_v1.md`: `manual_gate_passed`, `fully_scored_rows = 10`
- dimension pass rates: groundedness `0.9000`, citation support `1.0000`, clarification/refusal `0.9000`, domain routing `1.0000`
- `reports/project_verification_runner_2026-05-08.md`: `overall_status = passed`
- verifier summary now links `llamafactory_gpu_smoke_report = reports/llamafactory_gpu_smoke_2026-05-06.json`

## 4. 距离面试还差什么

- sample10 当前是 `assistant-assisted source-check review`，不能说成独立人工专家审查；如果要更强口径，需要项目 owner 抽查并确认。
- 48 行 full review pack 仍未填写，`reports/manual_quality_review_summary_v1.md` 仍是 `fully_scored_rows = 0`。
- dedicated `llamafactory-train` clean-room CUDA 仍未完成；历史 GPU env 已跑通 SFT/DPO smoke，但不能替代 clean-room CUDA reproduction。
- 跨机器 conda/CUDA 一键复现仍未验证。

## 5. 学习与面试要点

- 质量审查不应该只追求全满分；保留低分 notes 能证明你真的审查过边界缺陷。
- 评测管线必须幂等，否则自动重建中间产物会破坏人工/辅助 review evidence。
- heavy evidence 不应该被 non-heavy verifier 强制每日重跑；更合理做法是引用最新已有 heavy report，同时保留 heavy boundary。
- 面试里要区分 `assistant-assisted source-check review`、`owner-confirmed review`、`independent human expert review`，否则 claim 容易说过头。

## 6. 自审结论

本轮关闭了 sample10 review gate 的可运行缺口，并修复了 verifier 覆盖标签和错误依赖当天 GPU smoke 的问题。active goal 仍不应标记 complete，因为 full-pack independent human review、dedicated clean-room CUDA 和 cross-machine reproduction 仍是明确缺口。
