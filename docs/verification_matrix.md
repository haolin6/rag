# 验证矩阵

这份矩阵只记录可验证 claim。面试中所有关键说法都应能回到这里，或回到它列出的报告与命令。

## 1. 最新 Gate 标记

本轮同步的最新 gate / evidence marker：

- `environment_manifest_consistency`
- `environment_reproducibility_claim_policy`
- `llamafactory_env_manifest_alignment`
- `llamafactory_historical_gpu_env_manifest_alignment`
- `llamafactory_env_boundary_regression`
- `langchain_local_model_gate`
- `llamafactory_gpu_smoke_evidence`
- `manual_quality_review_full48_provenance_check`

## 2. 训练主线

| Claim | Status | Evidence | Command / Artifact | Boundary |
| --- | --- | --- | --- | --- |
| `studentaid round4 SFT` 是回答生成主基座 | verified | `reports/training_progress.md`, `reports/lora_grounding_validation_round4_boosters_v1.md`, `reports/round4_sft_heldout_v2_metrics.json` | 阅读报告与 JSON 指标 | 单域证据最强，不代表全 domain 泛化 |
| `round4 SFT -> DPO` 是合理偏好增强路径 | verified | `reports/preference_eval_round4_vs_dpo_metrics.json` | 查看 `pairwise_win_rate_vs_prev = 0.9` | 不能说 DPO 完全替代 SFT |
| tool policy 是独立策略线 | verified | `reports/tool_router_sft_v2_report.md`, `reports/tool_light_rl_gate_report.md` | 查看 action / clarification 指标 | clarification 未过线，因此不进入 RL |
| 当前有 scorecard / gate 控制迭代 | verified | `reports/alignment_scorecard_current_system_v2.md` | 阅读 scorecard 报告 | gate 是停止条件证据，不是 RL 完成证据 |

## 3. Routed-Agent / RAG / LangChain

| Claim | Status | Evidence | Command / Artifact | Boundary |
| --- | --- | --- | --- | --- |
| 四域 routed-agent demo 已实现 | verified | `src/runtime/*`, `src/agents/*`, `configs/domains/*.yaml`, `docs/public_service_routed_agent_demo.md` | `python -m src.runtime.cli chat --mode routed ...` | 教学级 demo，不是生产平台 |
| 四域 v1 采用 routed-agent + RAG，而不是每域单独训练模型 | verified | `docs/project_handbook.md`, `reports/interview/训练到Agent迁移答法.md` | 阅读架构取舍说明 | 架构选择，不是新增训练结果 |
| router / agent / retrieval / fallback 链路可运行 | verified | `reports/domain_router_eval_v1_report.csv`, `reports/agent_dialogue_eval_v1_report.csv` | `python -m src.runtime.cli eval-router`; `python -m src.runtime.cli eval-agent` | 小型离线评测集 |
| LangChain backend 已接入 | verified | `src/agents/langchain_backend.py`, `src/rag/langchain_adapter.py` | `python -m src.runtime.cli eval-agent --agent-backend langchain --embedding-backend tfidf` | 顶层 router 仍是自建 runtime |
| `langchain + local-model` 有显式 gate | verified | `reports/langchain_local_model_gate_2026-05-08.json` | `scripts/check_langchain_local_model_gate.py` | 10-case path smoke 只证明路径；32-case quality bundle 才是质量证据 |
| boundary / paraphrase eval 覆盖边界样本 | verified | `data/eval/agent_dialogue_boundary_paraphrase_v1.jsonl`, `reports/interview_demo_boundary_paraphrase_report.csv` | `scripts/run_interview_demo.py` | 不代表任意 paraphrase 泛化 |

## 4. 环境与复现

| Claim | Status | Evidence | Command / Artifact | Boundary |
| --- | --- | --- | --- | --- |
| runtime 依赖有 manifest | verified | `requirements-runtime.txt`, `requirements.txt` | `scripts/verify_full_ml_env.py` | 本机 workspace venv 复现，不等于所有机器一键成功 |
| LlamaFactory dedicated env 与 historical GPU env 已分开记录 | verified | `environment-llamafactory-train.yml`, `environment-llamafactory-historical-gpu.yml`, `reports/environment_manifest_consistency_2026-05-08.json` | `environment_manifest_consistency` | dedicated env 仍是 CPU torch |
| 环境复现 claim policy 是安全的 | verified | `reports/environment_reproducibility_claim_policy_2026-05-08.json` | `environment_reproducibility_claim_policy` | 当前级别是 `claim_safe_with_dedicated_cuda_boundary` |
| dedicated env manifest 对齐状态已记录 | verified | `reports/llamafactory_env_manifest_alignment_2026-05-08.json` | `llamafactory_env_manifest_alignment` | 状态是 `known_cuda_torch_mismatch` |
| historical GPU env manifest 与历史 GPU smoke 对齐 | verified | `reports/llamafactory_historical_gpu_env_manifest_alignment_2026-05-08.json` | `llamafactory_historical_gpu_env_manifest_alignment` | 证明历史环境，不证明 dedicated clean-room CUDA |
| CUDA 边界回归检查通过 | verified | `reports/llamafactory_env_boundary_regression_2026-05-08.json` | `llamafactory_env_boundary_regression` | 防止把 CPU-only dedicated env 说成 GPU-ready |
| LlamaFactory SFT/DPO smoke 曾在 GPU 上跑通 | verified | `reports/llamafactory_gpu_smoke_2026-05-06.json`, `reports/llamafactory_gpu_smoke_evidence_check_2026-05-08.json` | `llamafactory_gpu_smoke_evidence` | 历史 GPU 环境证据，不是全新 clean-room GPU 复现 |

## 5. Manual / Assisted Quality Review

| Claim | Status | Evidence | Command / Artifact | Boundary |
| --- | --- | --- | --- | --- |
| 48 条 full pack 已完成 assistant-assisted source-check review | verified | `reports/manual_quality_review_pack_v1.csv`, `reports/manual_quality_review_summary_v1.json`, `reports/manual_quality_review_validation_v1.json` | `python -m src.eval.summarize_manual_review --input-csv reports\manual_quality_review_pack_v1.csv ...` | 不是独立人工专家评审 |
| 48 条 review provenance 已校验 | verified | `reports/manual_quality_review_full48_provenance_check_v1.json` | `manual_quality_review_full48_provenance_check` | provenance 是 `assistant_assisted_source_check_2026-05-08` |
| sample10 仍可作为演示子集 | verified | `reports/manual_quality_review_sample10_summary_v1.json` | `python -m src.eval.manual_review_cli --input-csv reports\manual_quality_review_sample10_v1.csv --list` | sample10 是抽样入口，不再是唯一审查证据 |

## 6. 总控与可追溯性

| Claim | Status | Evidence | Command / Artifact | Boundary |
| --- | --- | --- | --- | --- |
| 总验证 runner 已建立 | verified | `reports/project_verification_runner_2026-05-08.json` | `scripts/run_project_verification.py` | runner 不运行 heavy clean-room GPU training |
| claim gate 已建立 | verified | `reports/project_claim_gates_2026-05-08.json` | `scripts/check_project_claim_gates.py` | gate 只证明当前 claim 安全 |
| artifact hash manifest 已建立 | verified | `reports/project_artifact_manifest_check_2026-05-08.json` | `scripts/check_project_artifact_manifest.py` | manifest 是文件存在与 hash 证据 |
| completion audit 已建立 | verified | `reports/goal_completion_audit_2026-05-08.json` | `scripts/build_goal_completion_audit.py` | 只有所有 checklist verified 才能关闭 goal |

## 7. 当前不可 Claim

| Statement | Status | Reason |
| --- | --- | --- |
| multi-agent review loop 已接入 routed-agent demo | verified | `src/review/multiagent_review.py`, `src/runtime/engine.py`, `src/runtime/cli.py`, `data/eval/multiagent_review_v1.jsonl`, `reports/multiagent_review_v1_report.csv`; 只证明 deterministic reviewer ensemble 与 override 行为 |
| FastAPI + 静态 Web demo 已接入 | verified | `src/web/app.py`, `web/static/*`, `requirements-runtime.txt`; 本轮已用 `/api/health` 和 `/api/chat` 冒烟 |
| 自然中文短问法 contextualization 已接入 | verified | `src/runtime/query_expansion.py`, `data/eval/agent_dialogue_short_query_v1.jsonl`, `reports/agent_dialogue_short_query_v1_report.csv`, `reports/short_query_contextualization_fix_2026-05-12.md`; 保留真正模糊问题的澄清 |
| 当前阶段不需要在线训练大模型 | verified | `docs/model_tiering_and_cost_control.md`; 结论是先做 eval-gated orchestration，后续只有稳定失败切片才考虑 SFT/DPO 或 API reviewer |
| 已完成 RL 训练 | unverified | 当前 gate 明确建议不进入 RL |
| 已完成生产级多 agent 平台 | unverified | 当前是四域 routed-agent demo |
| 已完成严格多 domain 泛化验证 | unverified | 当前是教学级小知识库与离线 eval |
| dedicated `llamafactory-train` clean-room CUDA 已完成 | unverified | CUDA 对齐安装尝试超时，torch 仍是 CPU build |
| assistant-assisted review 等于独立专家人工评审 | unverified | provenance 明确是 assistant-assisted source-check |
