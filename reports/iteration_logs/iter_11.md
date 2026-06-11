# Iteration 11：Full ML Stack Clean-Room 安装验证

## 1. 本轮目标

本轮选择 backlog 中的 P1 缺口：`full ML stack clean-room install 未验证`。

目标是验证根目录 `requirements.txt` 不只是当前 `minimind` 环境快照，而是能在项目内新 venv 中安装，并能导入完整 ML 栈。

## 2. 为什么这一轮值得先做

这是环境可复现性里最影响可信度的缺口。此前已经验证：

- `requirements-runtime.txt` 可复现 routed-agent runtime。
- 当前 `minimind` 环境可导入 full ML stack。

但还缺一条证据：`requirements.txt` 是否能在 clean-room venv 中真正安装。没有这条证据时，面试里只能说“依赖已文档化”，不能说“full ML manifest 已验证”。

## 3. 本轮调整了什么

- 新增 `scripts/verify_full_ml_env.py`
- 新增 `reports/full_ml_stack_preflight_2026-05-05.md`
- 新增 `reports/full_ml_stack_preflight_2026-05-05.json`
- 新增 `reports/full_ml_cleanroom_install_2026-05-05.md`
- 新增 `reports/full_ml_cleanroom_install_2026-05-05.json`
- 新增 full ML clean-room routed-agent 输出：
  - `reports/full_ml_cleanroom_router_report.csv`
  - `reports/full_ml_cleanroom_agent_langchain_report.csv`
  - `reports/full_ml_cleanroom_boundary_report.csv`
- 更新 `docs/environment_reproducibility.md`
- 更新 `docs/verification_matrix.md`
- 更新 `docs/interview_gap_backlog.md`
- 更新 `docs/project_handbook.md`
- 更新 `README.md`
- 更新 `reports/interview/面试Q&A.md`
- 更新 `reports/interview/训练到Agent迁移答法.md`

## 4. 验证命令

创建 workspace clean-room venv：

```powershell
C:\Users\haolin6\anaconda3\envs\minimind\python.exe -m venv .venv_full_ml_cleanroom
```

该命令在 `ensurepip` 阶段失败，但已生成 Python 3.10 venv。随后用当前已验证的 `minimind` pip 为目标 venv 安装 pip：

```powershell
C:\Users\haolin6\anaconda3\envs\minimind\python.exe -m pip --python .venv_full_ml_cleanroom\Scripts\python.exe install --upgrade pip
```

安装 full ML manifest：

```powershell
C:\Users\haolin6\anaconda3\envs\minimind\python.exe -m pip --python .venv_full_ml_cleanroom\Scripts\python.exe install -r requirements.txt
```

生成 full ML clean-room 报告：

```powershell
.venv_full_ml_cleanroom\Scripts\python.exe scripts\verify_full_ml_env.py --workspace . --requirements requirements.txt --cleanroom-install --report-out reports\full_ml_cleanroom_install_2026-05-05.md --json-out reports\full_ml_cleanroom_install_2026-05-05.json
```

验证 routed-agent smoke：

```powershell
.venv_full_ml_cleanroom\Scripts\python.exe -m src.runtime.cli eval-router --embedding-backend tfidf --output-path reports\full_ml_cleanroom_router_predictions.jsonl --metrics-out reports\full_ml_cleanroom_router_report.csv --details-out reports\full_ml_cleanroom_router_details.jsonl
.venv_full_ml_cleanroom\Scripts\python.exe -m src.runtime.cli eval-agent --agent-backend langchain --embedding-backend tfidf --output-path reports\full_ml_cleanroom_agent_langchain_predictions.jsonl --metrics-out reports\full_ml_cleanroom_agent_langchain_report.csv --details-out reports\full_ml_cleanroom_agent_langchain_details.jsonl
.venv_full_ml_cleanroom\Scripts\python.exe -m src.runtime.cli eval-agent --agent-backend langchain --embedding-backend tfidf --cases data\eval\agent_dialogue_boundary_v1.jsonl --output-path reports\full_ml_cleanroom_boundary_predictions.jsonl --metrics-out reports\full_ml_cleanroom_boundary_report.csv --details-out reports\full_ml_cleanroom_boundary_details.jsonl
```

## 5. 结果

Full ML clean-room install：

- Status: `PASS`
- Python: `.venv_full_ml_cleanroom\Scripts\python.exe`
- `torch`: `2.10.0+cu130`
- CUDA available: `True`
- CUDA version: `13.0`
- GPU: `NVIDIA GeForce RTX 5080 Laptop GPU`
- `pip check`: `No broken requirements found.`

Routed-agent smoke：

| Eval | Case Count | Key Result |
| --- | --- | --- |
| Router | 12 | `domain_accuracy = 1.0000`, `top2_recall = 1.0000` |
| Agent teaching eval | 10 | all tracked metrics `1.0000` |
| Boundary eval | 14 | all tracked metrics `1.0000` |

## 6. 本轮关闭了什么

关闭：

- `full ML stack clean-room install 未验证`

仍不能 claim：

- 任意新机器都能一键复现。CUDA driver、显卡、网络镜像仍可能变化。
- LlamaFactory 端到端 SFT / DPO 训练已经在 clean-room 环境完整跑完。
- local-model 大规模质量评测已经完成。

## 7. 还差什么

当前剩余高价值缺口：

- 更大规模 `langchain + local-model` 质量评测。
- 第三批自然语言 paraphrase boundary cases。
- 5 分钟现场 demo 脚本。
- 英文版简历项目描述。

## 8. 自审结论

本轮是有效的环境复现补强。`requirements.txt` 现在不只是本机快照，而是已有 workspace clean-room 安装、导入、`pip check`、CUDA 和 routed-agent smoke 证据。

边界必须保留：这不是生产部署证明，也不是 LlamaFactory 训练全链路 clean-room 证明。
