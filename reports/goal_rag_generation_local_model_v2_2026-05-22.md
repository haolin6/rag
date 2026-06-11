# RAG 生成与本地模型路径 v2 - 2026-05-22

## 目标

本轮改的是检索之后的回答生成边界。

- `template` 模式继续作为确定性基线。
- `local-model` 模式只在证据充分的 RAG 问答里加载本地模型。
- 状态查询和转人工这类工具边界问题直接返回确定性说明，不加载本地模型。
- CLI 新增 `--local-model-max-new-tokens`，用于控制生成长度，方便快速冒烟测试。

## 代码改动

- `src/agents/generators.py`
  - 重写了之前包含乱码和语法错误的生成器文件。
  - 新增 `_deterministic_tool_answer()`，覆盖申请状态查询、贷款服务状态查询、转人工三类工具边界。
  - 在加载本地模型前增加“无证据兜底”。
  - 本地模型 RAG 路径保持为：检索证据 -> 拼接提示词 -> 本地模型生成 -> 引用标记保护。
- `src/runtime/engine.py`
  - 把 `local_model_max_new_tokens` 传给 `LocalModelAnswerGenerator`。
- `src/runtime/cli.py`
  - 新增 `--local-model-max-new-tokens` 参数。

## 验证

编译检查：

```powershell
.venv_full_ml_cleanroom\Scripts\python.exe -m compileall src\agents\generators.py src\runtime\engine.py src\runtime\cli.py
```

工具路径冒烟测试：

```powershell
.venv_full_ml_cleanroom\Scripts\python.exe -m src.runtime.cli chat --embedding-backend tfidf --agent-backend native --response-mode local-model --local-model-max-new-tokens 64 --query "我想看我的 TPD 申请状态，不过我现在没带申请编号。" --debug
```

结果：

- 路由领域：`studentaid`
- 使用工具：`query_application_status`
- 是否需要澄清：`true`
- 回答内容：要求补充申请编号或账户末四位
- 是否加载本地模型：不需要

RAG 本地模型冒烟测试：

```powershell
.venv_full_ml_cleanroom\Scripts\python.exe -m src.runtime.cli chat --embedding-backend tfidf --agent-backend native --response-mode local-model --local-model-max-new-tokens 96 --query "Medicare Part B 晚注册会不会有罚金？" --debug
```

结果：

- 路由领域：`medicare`
- 使用工具：`retrieve_knowledge`
- 检索到的证据：`medicare_001`、`medicare_002`、`medicare_004`
- 回答中包含 `[1]`、`[2]` 引用标记
- 最终任务成功：`true`

本地模型质量评测：

```powershell
.venv_full_ml_cleanroom\Scripts\python.exe -m src.runtime.cli eval-agent --embedding-backend tfidf --agent-backend native --response-mode local-model --local-model-max-new-tokens 96 --cases data\eval\agent_dialogue_local_model_quality_v1.jsonl --output-path reports\goal_baseline_2026_05_22\agent_dialogue_local_model_quality_rag_v2_predictions.jsonl --metrics-out reports\goal_baseline_2026_05_22\agent_dialogue_local_model_quality_rag_v2_report.csv --details-out reports\goal_baseline_2026_05_22\agent_dialogue_local_model_quality_rag_v2_details.jsonl
```

指标：

- 样本数：`32`
- 领域准确率：`1.0000`
- 有证据回答率：`1.0000`
- 引用支持率：`1.0000`
- 澄清准确率：`1.0000`
- 最终任务成功率：`1.0000`

质量审计：

```powershell
.venv_full_ml_cleanroom\Scripts\python.exe -m src.eval.local_model_quality_audit --cases data\eval\agent_dialogue_local_model_quality_v1.jsonl --predictions reports\goal_baseline_2026_05_22\agent_dialogue_local_model_quality_rag_v2_predictions.jsonl --metrics-out reports\goal_baseline_2026_05_22\agent_dialogue_local_model_quality_rag_v2_audit_report.csv --details-out reports\goal_baseline_2026_05_22\agent_dialogue_local_model_quality_rag_v2_audit_details.jsonl
```

指标：

- 非空回答率：`1.0000`
- 中文回答率：`1.0000`
- 提示词泄露通过率：`1.0000`
- 内部工具名泄露通过率：`1.0000`
- 可回答样本有引用率：`1.0000`
- 可回答样本有引用标记率：`1.0000`
- 预期来源支持率：`1.0000`
- 兜底安全率：`1.0000`
- 质量门禁通过：`1.0000`

模板路径回归：

- `agent_dialogue_template_rag_v2_report.csv`：核心指标全部 `1.0000`
- `agent_dialogue_boundary_template_rag_v2_report.csv`：核心指标全部 `1.0000`
- `agent_dialogue_short_query_template_rag_v2_report.csv`：核心指标全部 `1.0000`
- `multiagent_review_template_rag_v2_report.csv`：核心指标全部 `1.0000`

## 面试可用说法

可以说：

> 我把回答生成分成两条路径：状态查询、转人工这类工具边界问题不交给大模型自由生成，而是由工具策略直接返回澄清或边界说明；真正的政策问答才进入 RAG 路径，把检索到的证据片段放进本地 Qwen 提示词，让模型做证据约束回答，并用引用标记和引用审计检查是否被证据支撑。

不要说：

> 这是生产级在线 RAG 系统。

## 当前边界

- 仍然是本地小评测集，不代表大规模真实流量。
- 四个领域当前共享基础本地模型；StudentAid 的 LoRA 训练产物尚未按领域自动接入运行时。
- 检索默认仍是 TF-IDF；句向量后端已经可跑，但当前消融没有证明应替换默认后端。
