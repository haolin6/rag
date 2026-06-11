# Iteration 17：Interview Demo Runner 脚本化

## 1. 本轮目标

本轮选择 backlog 中的 P2 缺口：自动化 demo runner，把 5 分钟现场演示命令封装成可重复执行脚本。

由于人工 review pack 的 reviewer 字段需要真实人工填写，本轮不伪造人工标签，而是先处理可以自动完成的演示脚本化缺口。

## 2. 为什么这一轮值得先做

5 分钟现场演示脚本已经存在，但它仍要求手工复制多条命令。面试或录屏时，这会带来三个风险：

- 命令复制错误。
- 临场输出不可追溯。
- 跑通了 demo，但没有统一报告保存结果。

因此需要一个 runner，把可现场运行的部分固定成一条命令，并产出 Markdown/JSON 证据。

## 3. 本轮调整了什么

- 新增 `scripts/run_interview_demo.py`
- 生成 `reports/interview_demo_runner_2026-05-05.md`
- 生成 `reports/interview_demo_runner_2026-05-05.json`
- 生成/刷新 `reports/interview_demo_router_report.csv`
- 生成/刷新 `reports/interview_demo_boundary_paraphrase_report.csv`
- 更新 `reports/interview/5分钟现场演示脚本.md`
- 更新 `docs/verification_matrix.md`
- 更新 `docs/interview_gap_backlog.md`
- 更新 `docs/project_handbook.md`
- 更新 `README.md`
- 更新 `reports/interview/README.md`
- 更新 `reports/interview/面试Q&A.md`

## 4. 运行命令

```powershell
.venv_full_ml_cleanroom\Scripts\python.exe scripts\run_interview_demo.py --report-out reports\interview_demo_runner_2026-05-05.md --json-out reports\interview_demo_runner_2026-05-05.json
```

输出：

- `running single_domain_medicare_chat...`
- `running cross_domain_fallback_chat...`
- `running domain_router_eval...`
- `running paraphrase_boundary_eval...`
- `wrote markdown report to reports\interview_demo_runner_2026-05-05.md`
- `wrote json report to reports\interview_demo_runner_2026-05-05.json`

## 5. 验证结果

`reports/interview_demo_runner_2026-05-05.md` 显示：

- `Overall status = passed`
- router eval：`domain_accuracy = 1.0000`，`top2_recall = 1.0000`，`cross_domain_misroute_rate = 0.0000`
- paraphrase boundary eval：`case_count = 16`，所有 tracked metrics 为 `1.0000`

同步验证：

```powershell
.venv_full_ml_cleanroom\Scripts\python.exe -m compileall scripts\run_interview_demo.py
```

通过。

## 6. 这一步对应的学习/面试要点

- 现场 demo 不是临场复制命令，而应该是可重复、可落盘、可回看。
- live demo 不应该依赖 heavy local-model generation 或 LlamaFactory 训练；这些适合作为已落盘证据展示。
- runner 只证明 routed-agent demo path 可运行，不证明生产级多 agent 平台。

## 7. 还差什么

- 人工填写 `reports/manual_quality_review_pack_v1.csv` 并计算 pass rate。
- 更大范围的训练/环境验证脚本化仍未完成，例如 LlamaFactory 端到端训练 clean-room。
- 当前 runner 是面试 demo runner，不是完整 CI。

## 8. 自审结论

本轮关闭了“现场 demo 命令未脚本化”的缺口。它提升的是可演示性和可追溯性，不是新增模型能力。

验证矩阵应把它记录为面试交付物 `verified`，但不能外推成完整环境一键复现或生产部署能力。
