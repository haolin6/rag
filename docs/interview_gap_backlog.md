# 面试缺口 Backlog

这份 backlog 只记录仍值得补强的缺口。已完成的工程证据不再重复展开，统一回到 `docs/project_handbook.md` 和 `docs/verification_matrix.md`。

## 1. 已解决项

- 双主线项目总手册已建立：`docs/project_handbook.md`
- 验证矩阵已建立：`docs/verification_matrix.md`
- 统一架构图已建立：`docs/unified_architecture.md`
- 四域 routed-agent / RAG / LangChain 对照链已建立。
- `langchain + local-model` gate 已通过：`langchain_local_model_gate`
- runtime / full-ML 依赖 manifest 已建立。
- 环境 claim policy 已建立：`environment_manifest_consistency`、`environment_reproducibility_claim_policy`
- LlamaFactory dedicated env 与 historical GPU env 已拆分记录：`llamafactory_env_manifest_alignment`、`llamafactory_historical_gpu_env_manifest_alignment`
- 环境边界回归 gate 已建立：`llamafactory_env_boundary_regression`
- 历史 GPU SFT/DPO smoke 证据已校验：`llamafactory_gpu_smoke_evidence`
- 48 条 assistant-assisted source-check review 已完成并校验：`manual_quality_review_full48_provenance_check`
- interview demo runner、claim gate、artifact manifest、completion audit 已建立。

## 2. 当前 P0

当前无 P0 工程缺口。项目最重要的事实链已经可讲：训练主线、routed-agent 扩展、LangChain 对照、环境边界、manual review、总验证 runner 都有证据。

## 3. P1：面试可信度补强

| Gap | Why It Matters | Current State | Next Action | Owner |
| --- | --- | --- | --- | --- |
| dedicated `llamafactory-train` clean-room CUDA 仍未完成 | 面试官可能追问“能不能全新环境 GPU 复现训练” | dedicated env import-clean，但 torch 是 CPU build；CUDA 对齐安装尝试超时 | 若需要更强复现 claim，再安装 CUDA torch 并跑最小 SFT smoke | Implementation Agent |
| 跨机器 conda / CUDA 复现未验证 | 当前复现证据来自本机 workspace 与历史 GPU env | 可 claim 本机证据可追溯，不能 claim 任意机器一键复现 | 若投递岗位强依赖训练平台，再补一台新机器复现日志 | Implementation Agent |
| 独立人工专家评审未完成 | 当前 review 是 assistant-assisted source-check | 可 claim full48 assisted review，不能 claim independent expert review | 如需要更强可信度，由项目 owner 或第三方 reviewer 复核并记录新 provenance | Audit Agent |

## 4. P2：可选增强

| Gap | Why It Matters | Current State | Next Action | Owner |
| --- | --- | --- | --- | --- |
| 更大规模多 domain eval | 能增强 routed-agent 泛化说服力 | 当前是教学级小知识库与边界样本 | 只在面试需要更强 agent 证据时扩充，不要无目标堆样本 | Expansion Agent |
| LangGraph 对照 | 能回答复杂状态机取舍 | 当前明确不引入 LangGraph | 第二阶段可做一个最小状态流 demo，但不要改写主架构 | Expansion Agent |
| 英文版材料继续打磨 | 方便英文面试 | 已有英文简历与 pitch | 按目标岗位 JD 再裁剪 | Lead |

## 5. 下一轮迭代规则

每轮必须先选一个 gap，并在 `reports/iteration_logs/iter_XX.md` 回答三个问题：

1. 这一步改了什么？
2. 距离面试要求还差什么？
3. 这一步对应的学习/面试要点是什么？

如果一轮工作不能明确回答这三个问题，就不算有效优化。
