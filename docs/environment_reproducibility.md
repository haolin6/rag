# 环境复现说明

这份文档用于关闭“项目只有本机能跑、依赖不可审计”的缺口。它记录当前已验证环境、最小依赖 manifest、复现命令和仍未验证的边界。

## 1. 当前已验证环境

- 操作系统：Windows，本地工作目录为 `C:\Users\haolin6\Desktop\new project`
- Python 环境：`C:\Users\haolin6\anaconda3\envs\minimind`
- Python 版本：`3.10.19`
- runtime 依赖 manifest：`requirements-runtime.txt`
- full ML 依赖 manifest：`requirements.txt`

当前版本快照来自本机 `minimind` 环境，核心包版本如下：

| Package | Version | 用途 |
| --- | --- | --- |
| `torch` | `2.10.0+cu130` | 本地模型推理、LoRA/DPO 评测脚本 |
| `transformers` | `4.57.1` | 本地模型加载与生成 |
| `peft` | `0.7.1` | LoRA adapter 加载 |
| `accelerate` | `1.12.0` | transformers/PEFT 加载辅助 |
| `trl` | `0.13.0` | DPO / RLHF 相关训练栈 |
| `sentence-transformers` | `2.3.1` | 可选 dense retrieval backend |
| `scikit-learn` | `1.5.1` | 默认 `tfidf` 检索与相似度 |
| `PyYAML` | `6.0.3` | domain manifest 加载 |
| `datasets` | `3.6.0` | Hugging Face 数据处理 |
| `langchain` | `1.2.17` | LangChain 对照 backend |
| `langchain-core` | `1.3.2` | LangChain retriever / prompt / runnable 组件 |

## 2. 从零复现的推荐命令

在一台新机器上，如果目标是复现四域 routed-agent demo，建议先创建独立 conda 环境，再安装 runtime manifest：

```powershell
conda create -n llm-agent-interview python=3.10 -y
conda activate llm-agent-interview
python -m pip install --upgrade pip
python -m pip install -r requirements-runtime.txt
```

如果目标是复现本地模型推理或训练/评测脚本，再安装 full ML manifest：

```powershell
python -m pip install -r requirements.txt
```

如果 `torch==2.10.0+cu130` 无法解析，先根据目标机器 CUDA/CPU 情况安装匹配的 PyTorch wheel，再执行：

```powershell
python -m pip install -r requirements.txt --no-deps
```

当前已经验证：

- `requirements-runtime.txt` 能在项目内 clean venv 安装并跑通 routed-agent smoke。
- `requirements.txt` 已与当前 `minimind` 环境做版本核对。
- `requirements.txt` 能在项目内 `.venv_full_ml_cleanroom` 安装，并通过 full ML 栈导入、版本匹配、`pip check`、CUDA runtime 记录和 routed-agent smoke。

当前还没有验证：

- Conda 形式的新环境一键创建与安装。当前 full ML clean-room 证据来自 workspace venv，而不是 `conda create`。
- LlamaFactory 端到端 SFT / DPO 训练在 clean-room 环境完整跑通。

## 3. 最小验证命令

### 3.1 依赖导入检查

```powershell
C:\Users\haolin6\anaconda3\envs\minimind\python.exe -c "import torch, transformers, peft, sentence_transformers, sklearn, yaml, langchain, langchain_core, datasets, huggingface_hub, numpy; print('IMPORT_OK')"
```

### 3.2 Routed-agent smoke

```powershell
.venv_cleanroom_runtime\Scripts\python.exe -m src.runtime.cli eval-router --embedding-backend tfidf
.venv_cleanroom_runtime\Scripts\python.exe -m src.runtime.cli eval-agent --agent-backend langchain --embedding-backend tfidf
```

### 3.3 本地模型加载

```powershell
C:\Users\haolin6\anaconda3\envs\minimind\python.exe -m src.inference.load_local_model --cpu-only
```

本地模型加载依赖 `models/Qwen3-4B-Instruct-2507` 已存在。该命令可能较慢，不属于本轮 manifest smoke 的必要条件。

### 3.4 Full ML clean-room 验证

```powershell
C:\Users\haolin6\anaconda3\envs\minimind\python.exe -m venv .venv_full_ml_cleanroom
C:\Users\haolin6\anaconda3\envs\minimind\python.exe -m pip --python .venv_full_ml_cleanroom\Scripts\python.exe install --upgrade pip
C:\Users\haolin6\anaconda3\envs\minimind\python.exe -m pip --python .venv_full_ml_cleanroom\Scripts\python.exe install -r requirements.txt
.venv_full_ml_cleanroom\Scripts\python.exe scripts\verify_full_ml_env.py --workspace . --requirements requirements.txt --cleanroom-install --report-out reports\full_ml_cleanroom_install_2026-05-05.md --json-out reports\full_ml_cleanroom_install_2026-05-05.json
.venv_full_ml_cleanroom\Scripts\python.exe -m src.runtime.cli eval-router --embedding-backend tfidf --output-path reports\full_ml_cleanroom_router_predictions.jsonl --metrics-out reports\full_ml_cleanroom_router_report.csv --details-out reports\full_ml_cleanroom_router_details.jsonl
.venv_full_ml_cleanroom\Scripts\python.exe -m src.runtime.cli eval-agent --agent-backend langchain --embedding-backend tfidf --output-path reports\full_ml_cleanroom_agent_langchain_predictions.jsonl --metrics-out reports\full_ml_cleanroom_agent_langchain_report.csv --details-out reports\full_ml_cleanroom_agent_langchain_details.jsonl
.venv_full_ml_cleanroom\Scripts\python.exe -m src.runtime.cli eval-agent --agent-backend langchain --embedding-backend tfidf --cases data\eval\agent_dialogue_boundary_v1.jsonl --output-path reports\full_ml_cleanroom_boundary_predictions.jsonl --metrics-out reports\full_ml_cleanroom_boundary_report.csv --details-out reports\full_ml_cleanroom_boundary_details.jsonl
```

证据：

- `reports/full_ml_cleanroom_install_2026-05-05.md`
- `reports/full_ml_cleanroom_router_report.csv`
- `reports/full_ml_cleanroom_agent_langchain_report.csv`
- `reports/full_ml_cleanroom_boundary_report.csv`

### 3.5 项目级 non-heavy verification runner

当前已经新增一个项目级验证入口，用于串联 compile、full-ML preflight、interview demo runner 和 manual-review summary：

```powershell
.venv_full_ml_cleanroom\Scripts\python.exe scripts\run_project_verification.py --report-out reports\project_verification_runner_2026-05-05.md --json-out reports\project_verification_runner_2026-05-05.json
```

证据：

- `reports/project_verification_runner_2026-05-05.md`
- `reports/project_verification_runner_2026-05-05.json`
- `reports/project_verification_full_ml_preflight_2026-05-05.md`
- `reports/project_verification_full_ml_preflight_2026-05-05.json`

该 runner 当前结果为 `overall_status = passed`，但它明确不执行：

- LlamaFactory 端到端 SFT / DPO clean-room training
- 新机器上的 conda 环境创建与 CUDA 驱动匹配验证

因此它是 non-heavy verification control plane，不是完整训练复现证明。

### 3.6 LlamaFactory training preflight

当前已经新增 LlamaFactory clean-room training preflight：

```powershell
.venv_full_ml_cleanroom\Scripts\python.exe scripts\assess_llamafactory_cleanroom.py --report-out reports\llamafactory_cleanroom_preflight_2026-05-05.md --json-out reports\llamafactory_cleanroom_preflight_2026-05-05.json
```

证据：

- `reports/llamafactory_cleanroom_preflight_2026-05-05.md`
- `reports/llamafactory_cleanroom_preflight_2026-05-05.json`

当前结论：

- `readiness = structural_assets_ready_but_environment_spec_mismatch`
- `end_to_end_training_status = not_run_heavy_boundary`

含义：

- LlamaFactory repo、训练配置、dataset 映射、数据文件、模型路径和历史输出目录都存在。
- 当前 Python 可以导入 `llamafactory.cli`。
- 但当前 `.venv_full_ml_cleanroom` 不满足 LlamaFactory upstream `pyproject.toml` 的训练环境要求。
- LlamaFactory upstream 当前要求 `Python >= 3.11.0`，而 `.venv_full_ml_cleanroom` 是 Python 3.10。
- `accelerate / peft / trl` 等核心训练依赖也与 upstream spec 不匹配。

因此，训练级 clean-room 复现下一步不是直接运行训练，而是先创建 Python 3.11+ 且满足 LlamaFactory spec 的训练环境。

### 3.7 LlamaFactory training environment options

当前已经新增训练环境选项评估：

```powershell
.venv_full_ml_cleanroom\Scripts\python.exe scripts\assess_training_env_options.py --report-out reports\llamafactory_training_env_options_2026-05-05.md --json-out reports\llamafactory_training_env_options_2026-05-05.json
```

证据：

- `docs/llamafactory_training_env_decision.md`
- `reports/llamafactory_training_env_options_2026-05-05.md`
- `reports/llamafactory_training_env_options_2026-05-05.json`

当前结论：

- `recommendation = dedicated_env_import_ready_but_cpu_only_use_historical_gpu_for_current_smoke`
- base Anaconda Python 是 `3.13.5`，满足 LlamaFactory Python 版本要求，但不是隔离训练环境，且缺少若干训练依赖。
- `.venv_full_ml_cleanroom` 是 Python `3.10.19`，不满足 LlamaFactory upstream Python spec。
- `conda env list` 在当前 Codex sandbox 中触发权限/插件相关错误，因此不能 claim 当前 sandbox 已验证 conda env management。

决策：

- 不污染 base Anaconda。
- 不复用 Python 3.10 full-ML venv 做 LlamaFactory training。
- 如果后续确实需要训练级复现，创建独立 Python 3.11 或 3.12 LlamaFactory training env。

### 3.8 LlamaFactory training env manifest and smoke plan

当前已经新增计划态训练环境 manifest：

- `environment-llamafactory-train.yml`
- `docs/llamafactory_training_smoke_plan.md`

验证 manifest 形状：

```powershell
.venv_full_ml_cleanroom\Scripts\python.exe scripts\validate_training_env_manifest.py --manifest environment-llamafactory-train.yml --report-out reports\llamafactory_training_env_manifest_check_2026-05-05.md --json-out reports\llamafactory_training_env_manifest_check_2026-05-05.json
```

证据：

- `reports/llamafactory_training_env_manifest_check_2026-05-05.md`
- `reports/llamafactory_training_env_manifest_check_2026-05-05.json`

当前结论：

- `manifest_shape_passed`
- manifest 指向 `python=3.11`
- manifest 使用 editable local LlamaFactory：`-e ./repos/LlamaFactory`

边界：

- 这只证明 manifest 形状正确。
- 还没有执行 `conda env create -f environment-llamafactory-train.yml`。
- 还没有运行 SFT/DPO smoke。

## 4. Manifest 覆盖范围

`requirements-runtime.txt` 覆盖：

- 四域 routed-agent CLI
- `native / langchain` template response mode
- `tfidf` 检索

`requirements.txt` 额外覆盖：

- 可选 `sentence-transformers` 检索
- 本地模型推理脚本
- 回答侧、偏好侧、tool-router 的离线评测脚本

两个 manifest 都不直接覆盖：

- `repos/LlamaFactory` 自身的完整训练环境。LlamaFactory 是 vendored 上游仓库，应以其 `pyproject.toml` 为准。
- `repos/tau2-bench` 的完整 benchmark 环境。当前项目只借鉴和保留该仓库，不把它作为 routed-agent v1 的必需运行依赖。
- 新机器上的模型权重下载、CUDA 驱动匹配、显存容量验证。

## 5. 面试口径

可以讲：

- 项目现在有根目录 `requirements.txt`，依赖范围可审计。
- 四域 routed-agent runtime 已通过 `requirements-runtime.txt` 的 clean-room venv 验证。
- 当前 `minimind` 环境已经完成版本导入检查。
- full ML `requirements.txt` 已在 `.venv_full_ml_cleanroom` 安装并通过导入、版本、`pip check`、CUDA 与 routed-agent smoke。
- 项目级 non-heavy verification runner 已通过，覆盖 compile、full-ML preflight、interview demo 和 manual-review summary。
- LlamaFactory training preflight 已完成，结论是资产齐全但当前 full-ML venv 不满足 upstream training spec。
- LlamaFactory training env options 已评估，当前推荐独立 Python 3.11/3.12 training env。
- LlamaFactory training env manifest 与 smoke plan 已建立，manifest shape check 通过。
- routed-agent 的 `eval-router` 和 `eval-agent --agent-backend langchain` 可以用固定命令复现。
- `langchain + local-model` 已有单条 routed chat smoke 和 10-case teaching eval，见 `reports/langchain_local_model_smoke_2026-05-05.md` 与 `reports/langchain_local_model_full_eval_2026-05-05.md`。

需要限定：

- full ML clean-room 证据来自 workspace venv，不是 conda 环境创建验证。
- 本地模型加载依赖模型权重和硬件条件，不等同于纯 Python 依赖可用。
- `langchain + local-model` 的 10-case teaching eval 已验证，但仍不是大规模质量评测。
- 完整训练环境仍应参考 LlamaFactory，而不是只靠根目录 manifest。
- project verification runner 不等于 LlamaFactory 端到端训练 clean-room 已跑通。
- LlamaFactory preflight 不等于 SFT/DPO 训练已完成；它只是定位当前 blocker。
- training env options assessment 不等于训练环境已创建。
- manifest shape check 不等于 conda env 已创建或 training smoke 已通过。
