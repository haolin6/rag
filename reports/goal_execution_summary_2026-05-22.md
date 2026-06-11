# 目标执行总报告 - 2026-05-22

## 本轮改动

本轮围绕公共服务政策智能体项目，完成了基线冻结、分模块改进和最终回归。整体仍是面试演示级项目，不是生产级线上系统。

1. 基线冻结
   - 基线评测和后续回归结果统一保存到 `reports/goal_baseline_2026_05_22/`。

2. 查询扩展和路由/检索边界
   - 新增 `adaptive`、`full`、`none`、`routing-only`、`retrieval-only` 五种查询扩展模式。
   - 默认模式改为 `adaptive`。
   - 路由阶段继续使用扩展信号；检索阶段只对无历史的短问题使用扩展，避免长问题被扩展词拉偏。
   - 详细报告：`reports/goal_query_expansion_adaptive_2026-05-22.md`

3. 检索独立评测和知识切分
   - 新增检索独立评测脚本 `src/eval/retrieval_eval_runner.py`。
   - 新增知识切分模块 `src/rag/chunking.py`。
   - 新增知识切分构建脚本 `scripts/build_knowledge_chunks.py`。
   - 详细报告：`reports/goal_knowledge_chunking_v2_2026-05-22.md`

4. 工具策略 v2
   - 重写 `src/eval/run_tool_decision_rule_router_v1.py`。
   - 工具选择仍是确定性规则，但优先级更清楚：不调工具 -> 转人工 -> 状态查询工具 -> 政策检索。
   - 详细报告：`reports/goal_tool_policy_rule_v2_2026-05-22.md`

5. RAG 生成和本地模型路径
   - 重写 `src/agents/generators.py`。
   - `local-model` 模式现在只在证据充分的政策问答路径加载本地模型。
   - 状态查询和转人工这类边界请求直接走确定性说明，不加载大模型。
   - CLI 新增 `--local-model-max-new-tokens`，便于限制本地模型生成长度。
   - 详细报告：`reports/goal_rag_generation_local_model_v2_2026-05-22.md`

6. 审核回路 v2
   - 重写 `src/review/multiagent_review.py`，把风险词和覆盖回答改成可读中文。
   - 新增 `data/eval/multiagent_review_challenge_v2.jsonl`，覆盖真实中文风险表达。
   - 详细报告：`reports/goal_review_loop_v2_2026-05-22.md`

7. 向量化消融评测
   - 新增 `scripts/run_embedding_ablation.py`。
   - 下载本地稠密向量模型到 `models/bge-small-zh-v1.5`。
   - 跑了 TF-IDF 和句向量模型的同套对照评测。
   - 结论是：句向量 + 自适应扩展在当前小评测集上与 TF-IDF + 自适应扩展打平，没有证明应该立刻替换默认后端。
   - 详细报告：`reports/goal_embedding_ablation_runner_2026-05-22.md`

## 最终回归

最终回归结果在 `reports/goal_final_2026_05_22/`。

编译检查：

- `python -m compileall src`：通过

路由评测：

- `domain_router_final_report.csv`
- 样本数：`12`
- 领域准确率：`1.0000`
- 前二召回率：`1.0000`
- 跨领域误路由率：`0.0000`

端到端智能体评测：

- `agent_main_final_report.csv`：核心指标全部 `1.0000`
- `agent_boundary_final_report.csv`：核心指标全部 `1.0000`
- `agent_boundary_paraphrase_final_report.csv`：核心指标全部 `1.0000`
- `agent_short_query_final_report.csv`：核心指标全部 `1.0000`

检索独立评测：

- `retrieval_boundary_final_report.csv`
  - 有效评测样本数：`7`
  - 第一条命中率：`1.0000`
  - 前 K 条全部来源命中率：`1.0000`
  - 平均倒数排名：`1.0000`
- `retrieval_short_query_final_report.csv`
  - 有效评测样本数：`6`
  - 第一条命中率：`1.0000`
  - 前 K 条全部来源命中率：`1.0000`
  - 平均倒数排名：`1.0000`

向量化消融：

- `reports/goal_embedding_ablation_2026_05_22_dense/summary.csv`
- `tfidf + adaptive`：路由、智能体、检索主指标全部 `1.0000`
- `sentence-transformers + adaptive`：路由、智能体、检索主指标全部 `1.0000`
- 关闭查询扩展时，句向量短问题成功率高于 TF-IDF：`0.8750` 对 `0.3750`
- 全量查询扩展在两个后端上都会伤害边界检索：前 K 条全部来源命中率为 `0.8571`

工具策略评测：

- `tool_decision_eval_v1_report.csv`
  - 样本数：`24`
  - 动作准确率：`1.0000`
  - 错选工具率：`0.0000`
- `tool_decision_heldout_v2_report.csv`
  - 样本数：`48`
  - 动作准确率：`1.0000`
  - 错选工具率：`0.0000`
- `tool_decision_challenge_v1_report.csv`
  - 样本数：`24`
  - 动作准确率：`1.0000`
  - 错选工具率：`0.0000`

审核回路评测：

- `review_v1_final_report.csv`
  - 完全符合预期比例：`1.0000`
  - 审核覆盖次数：`2`
- `review_challenge_v2_final_report.csv`
  - 完全符合预期比例：`1.0000`
  - 审核覆盖次数：`3`

本地模型质量评测：

- `reports/goal_baseline_2026_05_22/agent_dialogue_local_model_quality_rag_v2_report.csv`
  - 样本数：`32`
  - 结构性指标全部 `1.0000`
- `reports/goal_baseline_2026_05_22/agent_dialogue_local_model_quality_rag_v2_audit_report.csv`
  - 质量门禁通过：`1.0000`

## 面试可用说法

可以说：

> 这个项目现在是一个四领域公共服务政策智能体演示。主链路是领域路由、领域智能体、RAG 检索或工具策略、草稿回答；审核链路是证据检查、引用核验、风险审查和最终协调。默认仍是 TF-IDF 路由/检索和确定性审核器，但我补了查询扩展消融、检索独立评测、工具策略保留集和挑战集、本地模型 RAG 质量检查、审核回路挑战集，所以每个改动都能回到离线评测证据。

也可以说：

> 本地模型模式不是所有请求都交给大模型。状态查询、转人工这类边界请求由工具策略直接处理；只有证据充分的政策问答才把检索片段放进本地 Qwen 提示词里生成答案。

不要说：

> 这个项目已经是生产级自主多智能体平台。

不要说：

> 已经证明语义向量全面优于 TF-IDF。

## 当前边界

- 稠密语义向量已经可以通过 `models/bge-small-zh-v1.5` 本地运行，但当前消融结果不足以支持把默认检索后端从 TF-IDF 切过去。
- 默认检索器仍是 TF-IDF；如果要用句向量，需要显式传入 `--embedding-backend sentence-transformers --sentence-transformer-model models\bge-small-zh-v1.5`。
- 审核回路仍是确定性规则系统，不是生产级自主多智能体平台。
- 知识库现在可以从 Markdown 或文本自动切分，但当前默认知识仍是本地精选片段，不是生产级爬虫或自动导入流水线。
- 指标来自小型本地离线评测集，适合面试证据和回归控制，不能代表大规模生产泛化。
