# 项目总手册

本手册是当前项目的唯一总入口。它把训练主线、四域 routed-agent 工程扩展、环境复现、证据边界和面试讲法统一成一个可讲、可查、可继续迭代的项目故事。

## 1. 项目定位

这个项目不是单纯的 RAG demo，也不是只做微调实验。推荐面试定位是：

> 我做了一个面向公共服务客服问答的 LLM 训练与 agent 工程闭环。主线从 grounded SFT、DPO 偏好对齐、tool router 到 scorecard/gate，解决“能不能基于证据回答、什么时候澄清、什么时候调工具、什么时候不该继续进入 RL”的问题；扩展线把这些能力迁移成 studentaid、ssa、irs、medicare 四域 routed-agent，并用 RAG 和 LangChain 对照链验证工程化能力。

两条主线的关系：

- 训练主线：`grounded SFT -> DPO -> tool router -> scorecard/gate`
- 工程扩展：`four-domain router -> domain agent -> RAG / clarification / fallback -> LangChain comparison`
- 叙事边界：routed-agent 是训练闭环后的工程扩展，不是推翻训练主线，也不是生产级多 agent 平台。

## 2. 为什么四域扩展用 routed-agent + RAG

第一版不建议给 `studentaid / ssa / irs / medicare` 每个 domain 单独训练一个模型。原因是这四个 domain 都是政策知识密集型场景，主要风险来自知识覆盖、引用依据、跨域边界和低置信度拒答，而不是底座语言能力不足。

更合适的 v1 架构是：

`User Query -> Domain Router -> Domain Agent -> Retrieval / Clarification / Fallback -> Final Answer`

这个选择能展示三类能力：

- RAG 原理：知识切块、召回、引用、证据不足时拒答。
- Agent 工程：domain registry、router、domain-specialist agent、fallback、debug trace。
- 框架取舍：顶层控制面自建，LangChain 只作为 retriever / prompt / chain 对照组件；暂不引入 LangGraph 复杂状态机。

## 3. 系统结构

训练与评测主线：

- 数据层：`data/sft`、`data/preference`、`data/eval`、`data/knowledge`
- 训练配置：`configs/llamafactory/*.yaml`
- 推理与分析：`src/inference/*`、`src/eval/*`、`src/analysis/*`
- 训练报告：`reports/training_progress.md`、SFT / DPO / tool-router 相关报告

四域 routed-agent 扩展：

- runtime：`src/runtime/*`
- RAG：`src/rag/*`
- agents：`src/agents/*`
- domain manifests：`configs/domains/*.yaml`
- knowledge chunks：`data/knowledge/<domain>/chunks_v1.jsonl`

统一架构图见 `docs/unified_architecture.md`。

## 4. 当前最强证据链

### 4.1 Grounded SFT

可讲结论：`studentaid round4 SFT` 是当前回答生成主基座，重点解决 grounded response、澄清、拒答和引用完整性。

证据：

- `reports/training_progress.md`
- `reports/key_experiment_doc2dial_studentaid_lora_sft_round4_boosters_v1.md`
- `reports/lora_grounding_validation_round4_boosters_v1.md`
- `reports/round4_sft_heldout_v2_metrics.json`

### 4.2 DPO 偏好对齐

可讲结论：`round4 SFT -> DPO` 是合理的局部增强路径，不能说 DPO 已完全替代 SFT。

证据：

- `reports/key_experiment_preference_dpo_from_studentaid_round4.md`
- `reports/preference_dpo_from_studentaid_round4_validation.md`
- `reports/preference_eval_round4_vs_dpo_metrics.json`
- 可讲指标：`pairwise_win_rate_vs_prev = 0.9`

### 4.3 Tool Router 与 RL gate

可讲结论：tool policy 应作为独立策略问题处理。`tool_router_sft_v2` 推进了 action / wrong-tool 边界，但 clarification 仍未过线，所以当前结论是“不进入 RL”，不是“已经完成 RL”。

证据：

- `reports/tool_router_sft_v2_report.md`
- `reports/tool_light_rl_gate_report.md`
- `reports/alignment_scorecard_current_system_v2.md`
- 可讲指标：`tool_decision_accuracy = 0.9792`、`tool_selection_accuracy = 0.9688`、`action_accuracy = 0.9583`、`clarification_accuracy = 0.6667`

### 4.4 四域 routed-agent / RAG / LangChain

可讲结论：四域 routed-agent demo 已形成工程闭环，覆盖 domain router、domain agent、RAG、fallback、clarification、native backend 和 LangChain backend。

证据：

- `docs/public_service_routed_agent_demo.md`
- `reports/domain_router_eval_v1_report.csv`
- `reports/agent_dialogue_eval_v1_report.csv`
- `reports/langchain_local_model_gate_2026-05-08.json`

`langchain_local_model_gate` 当前为 `PASS`。注意边界：10-case path smoke 只证明路径可跑；32-case quality bundle 才作为质量证据。

### 4.5 环境与训练复现

当前环境 claim 分成两层：

- runtime / full-ML clean-room：可用 `requirements-runtime.txt` 和 `requirements.txt` 在本机 workspace venv 中复现 routed-agent 与质量评测路径。
- LlamaFactory GPU smoke：历史 GPU 环境 `new_project` 已在 2026-05-06 跑通 SFT/DPO smoke，日志显示 `device: cuda:0`。

最新 gate 标记：

- `environment_manifest_consistency`
- `environment_reproducibility_claim_policy`
- `llamafactory_env_manifest_alignment`
- `llamafactory_historical_gpu_env_manifest_alignment`
- `llamafactory_env_boundary_regression`
- `llamafactory_gpu_smoke_evidence`

关键边界：

- dedicated `llamafactory-train` 环境已 import-clean，但当前仍是 CPU torch。
- CUDA 对齐安装尝试超时，不能 claim dedicated clean-room CUDA 已完成。
- 历史 GPU smoke 证明“训练 smoke 曾在 GPU 上跑通”，不证明“任意新机器一键复现 GPU 训练”。

### 4.6 Assisted Manual Review

48 条 full pack 已完成 assistant-assisted source-check review：

- `reports/manual_quality_review_summary_v1.json`
- `reports/manual_quality_review_validation_v1.json`
- `reports/manual_quality_review_full48_provenance_check_v1.json`

最新 gate 标记：

- `manual_quality_review_full48_provenance_check`

可讲结论：

- 48 条全部完成打分，整体 47/48 通过。
- `domain_routing` 48/48，通过率 100%。
- `citation_support` 48/48，通过率 100%。
- 这是 assistant-assisted source-check，不是独立人工专家评审。

## 5. 能讲什么，不能讲什么

可以讲：

- 做了 grounded SFT、DPO、tool router 和 scorecard/gate。
- 做了四域 routed-agent + RAG + LangChain 对照。
- 有 historical GPU SFT/DPO smoke 证据。
- 有 48 条 assistant-assisted source-check review。
- 有 verification runner、claim gate、artifact manifest 和 completion audit。

不能讲：

- 已完成 RL 训练。
- 已完成生产级多 agent 平台。
- 已完成严格多 domain 泛化验证。
- 已完成语音、多模态或预训练。
- dedicated `llamafactory-train` clean-room CUDA 已完成。
- assistant-assisted review 等于独立人工专家评审。

## 6. 面试讲法

30 秒：

> 我做的是一个公共服务客服问答方向的 LLM 训练与 agent 工程闭环。训练主线把 grounded SFT、DPO 偏好增强和 tool router 拆成独立能力线，用 scorecard/gate 判断是否继续训练或停止进入 RL；工程扩展上，我把能力迁移成 studentaid、ssa、irs、medicare 四域 routed-agent，用 RAG、fallback 和 LangChain 对照验证系统化 agent 能力。

3 分钟结构：

1. 起点：为什么先做单域 grounded SFT，解决引用、澄清、拒答和 hallucination。
2. 中段：为什么拆出 DPO 和 tool router，为什么用 scorecard/gate 控制迭代。
3. 扩展：为什么四域先做 routed-agent + RAG，而不是每域训练一个模型，以及 LangChain 只作为组件层接入。

追问策略：

- 训练向追问：讲 SFT / DPO / tool router / gate。
- 工程向追问：讲 registry / router / RAG / fallback / LangChain boundary。
- 可信度追问：直接回到 `docs/verification_matrix.md` 和 `reports/project_verification_runner_2026-05-08.json`。

## 7. 当前状态

当前工程证据已闭环，剩余工作是持续维护文档与面试材料同步。最新总验证入口：

- `reports/project_verification_runner_2026-05-08.json`
- `reports/project_claim_gates_2026-05-08.json`
- `reports/project_artifact_manifest_check_2026-05-08.json`
- `reports/goal_completion_audit_2026-05-08.json`

推荐阅读顺序：

1. `docs/project_handbook.md`
2. `docs/verification_matrix.md`
3. `docs/interview_gap_backlog.md`
4. `docs/unified_architecture.md`
5. `reports/interview/claim_boundary_cheat_sheet.md`
6. `reports/interview/5分钟现场演示脚本.md`
7. `reports/interview/面试Q&A.md`

## 2026-05-12 Goal 扩展：Review Loop 与 Web Demo

本轮在原有四域 routed-agent demo 上新增了一个可验收的 multi-agent review loop：

- `src/review/multiagent_review.py`：Evidence Researcher、Citation Verifier、Risk Reviewer、Coordinator。
- `src/runtime/engine.py`：新增 `run_with_review`。
- `src/runtime/cli.py`：新增 `chat --review-loop` 与 `eval-review`。
- `data/eval/multiagent_review_v1.jsonl`：包含 supported、fallback、clarification、无 citation、矛盾草稿等 case。
- `src/web/app.py` 与 `web/static/*`：FastAPI + 静态前端 demo。

验收命令：

```powershell
.venv_full_ml_cleanroom\Scripts\python.exe -m src.runtime.cli eval-review --embedding-backend tfidf --agent-backend native --response-mode template
.venv_full_ml_cleanroom\Scripts\python.exe -m src.runtime.cli chat --review-loop --embedding-backend tfidf --agent-backend native --response-mode template --query "Medicare Part B late enrollment penalty 晚注册会不会有罚金？"
.venv_full_ml_cleanroom\Scripts\python.exe -m uvicorn src.web.app:app --host 127.0.0.1 --port 8000
```

新增阅读入口：

- `docs/agentmockinterview_goal_execution_plan.md`
- `docs/multiagent_review_loop_design.md`
- `docs/model_tiering_and_cost_control.md`
- `docs/context_memory_skills_mcp_notes.md`
- `AGENTS.md`
