# Iteration 19：Project Verification Runner

## 1. 本轮目标

本轮选择 backlog 中的 P2 缺口：更大范围训练/环境验证脚本化封装。

目标是建立一个项目级 non-heavy verification runner，把当前可自动验证的关键路径串起来，并明确重型训练复现边界。

## 2. 为什么这一轮值得先做

前面已经分别有：

- full ML clean-room install 报告
- interview demo runner
- manual review summary
- compileall 检查

但这些证据分散在多条命令中。面试或复盘时，仍需要一个统一入口证明“当前可验证路径仍然能跑”，同时避免把 smoke 误说成完整训练复现。

## 3. 本轮调整了什么

- 新增 `scripts/run_project_verification.py`
- 生成 `reports/project_verification_runner_2026-05-05.md`
- 生成 `reports/project_verification_runner_2026-05-05.json`
- 生成 `reports/project_verification_full_ml_preflight_2026-05-05.md`
- 生成 `reports/project_verification_full_ml_preflight_2026-05-05.json`
- 更新 `docs/environment_reproducibility.md`
- 更新 `docs/verification_matrix.md`
- 更新 `docs/interview_gap_backlog.md`
- 更新 `docs/project_handbook.md`
- 更新 `README.md`
- 更新 `reports/interview/README.md`
- 更新 `reports/interview/面试Q&A.md`

## 4. 运行命令

```powershell
.venv_full_ml_cleanroom\Scripts\python.exe scripts\run_project_verification.py --report-out reports\project_verification_runner_2026-05-05.md --json-out reports\project_verification_runner_2026-05-05.json
```

输出：

- `running compile_sources...`
- `running full_ml_preflight...`
- `running interview_demo_runner...`
- `running manual_review_summary...`
- `overall_status: passed`
- `wrote markdown report to reports\project_verification_runner_2026-05-05.md`
- `wrote json report to reports\project_verification_runner_2026-05-05.json`

## 5. 验证结果

`reports/project_verification_runner_2026-05-05.md` 显示：

- `Overall status = passed`
- `manual_review_status = no_completed_human_labels`
- `manual_review_fully_scored_rows = 0`
- `interview_demo_status = passed`
- `full_ml_preflight_status = PASS`

同时明确 heavy boundaries：

- `LlamaFactory end-to-end SFT/DPO clean-room training = not_run_heavy_boundary`
- `Fresh conda environment creation on another machine = not_run_heavy_boundary`

## 6. 这一步对应的学习/面试要点

- 验证脚本要区分 smoke、preflight、report replay 和 heavy reproduction。
- 一个 runner 全绿不等于所有目标完成；它只能证明 runner 覆盖的范围。
- 面试中可以展示 project verification runner，但必须主动说明它不跑 LlamaFactory 端到端训练。

## 7. 还差什么

- 人工填写 `manual_quality_review_pack_v1.csv` 并重新运行 summarizer。
- 如果要继续补工程可信度，需要单独评估是否值得做 LlamaFactory 端到端训练 clean-room。
- 跨机器 conda 环境复现仍未验证。

## 8. 自审结论

本轮关闭了“项目级 non-heavy 验证入口分散”的缺口。它提高了可复现性和证据聚合能力。

不能把本轮说成“完整训练复现已完成”，因为 runner 明确把 LlamaFactory 训练标成 `not_run_heavy_boundary`。
