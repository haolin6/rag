# Iteration 27：Manual Review Handoff Checklist

## 1. 本轮目标

本轮继续推进 P1 缺口：人工质量审查标签未填写。

目标不是替用户填写人工标签，而是把下一步人工 review 的完整交接流程固定成一个可读 checklist，避免后续填表、校验、summary 和 claim 边界分散在多个文件里。

## 2. 为什么这一轮值得先做

当前已经有 sample10、reading form、validator 和 summary script，但真正执行人工 review 时仍需要在多个文件之间切换。这个状态容易造成两类问题：

- 漏跑 validator 或 summary。
- 填完几行后误以为已经可以 claim 完成人工质量审查。

因此本轮把人工 review 的输入文件、填写规则、命令、通过条件和面试答法集中到一个 handoff 文件。

## 3. 本轮调整了什么

- 新增 `docs/manual_quality_review_handoff.md`
- 更新 `scripts/run_project_verification.py`，把 handoff 文档纳入 artifact checks
- 更新 `docs/manual_quality_review_protocol.md`
- 更新 `docs/verification_matrix.md`
- 更新 `docs/interview_gap_backlog.md`
- 更新 `docs/project_handbook.md`
- 更新 `docs/project_completion_audit.md`
- 更新 `README.md`
- 更新 `reports/interview/README.md`

## 4. 运行命令

本轮主要是文档与 artifact check 更新。核心验证命令仍是项目级 non-heavy runner：

```powershell
.venv_full_ml_cleanroom\Scripts\python.exe scripts\run_project_verification.py --report-out reports\project_verification_runner_2026-05-05.md --json-out reports\project_verification_runner_2026-05-05.json
```

## 5. 这一步对应的学习/面试要点

- 人工 review 也需要可复现流程，而不是“我看过几个样本”。
- 面试中可以讲清楚：自动 eval 之后，我如何把边界样本交给人工审查、如何检查标签格式、如何聚合 pass rate、以及什么情况下仍不能 claim。
- 这一步仍属于 evidence pipeline，不是新增模型能力。

## 6. 还差什么

- 仍需要人工填写 `reports/manual_quality_review_sample10_v1.csv`。
- 仍需要重跑 `src.eval.validate_manual_review` 和 `src.eval.summarize_manual_review`。
- 当前 validation 仍是 `incomplete_no_review_values`。
- 当前 summary 仍是 `fully_scored_rows = 0`。
- LlamaFactory Python 3.11/3.12 clean training env 仍未创建。

## 7. 自审结论

本轮关闭的是“人工 review 交接流程分散”的问题。

本轮没有关闭“人工 review 已完成”的问题。任何面试材料仍必须把人工质量审查标成 `partial`，直到 sample10 CSV 有真实人工标签、validator 完整通过、summary 达到门槛。
