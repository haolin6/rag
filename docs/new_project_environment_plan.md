# `new project` 统一环境方案

## 结论

可以统一到一个环境，但目标不是当前默认的 `Python 3.13 + CPU torch` 环境，而是一个新的、可用 GPU 的 `Python 3.13` 环境。

建议把统一环境放到下面这个前缀路径中，并把它视作环境名 `new project`：

```text
C:\Users\haolin6\anaconda3\envs\new project
```

之所以不用 `conda create -n`，而改用 `--prefix`，是因为环境名里有空格。这样更稳，后续激活时也能明确引用整段路径。

## 为什么现在不能直接统一到当前 3.13

当前默认 `Python 3.13` 环境的问题有两个：

1. `torch` 是 CPU 版，不是 CUDA 版。
2. 缺少 `datasets`、`accelerate`、`peft`、`trl` 等训练依赖。

这意味着：

- 纯 JSON 数据处理脚本大概率能跑。
- 本地模型加载、翻译脚本、LlamaFactory 训练这三类依赖 GPU / 训练栈的步骤，不适合直接迁过去。

## 统一环境的目标

统一后的 `new project` 环境应同时满足：

- Python 3.13
- CUDA 版 PyTorch
- 能跑现有的本地 Qwen 模型加载脚本
- 能跑现有的数据处理脚本
- 能跑 LlamaFactory 的最小 LoRA SFT

## 安装顺序

### 1. 创建环境

```powershell
conda --no-plugins create --prefix "C:\Users\haolin6\anaconda3\envs\new project" python=3.13 -y
```

### 2. 激活环境

```powershell
conda activate "C:\Users\haolin6\anaconda3\envs\new project"
```

### 3. 升级基础打包工具

```powershell
python -m pip install --upgrade pip setuptools wheel
```

### 4. 安装 CUDA 版 PyTorch

优先使用官方 PyTorch 的 CUDA 13.0 wheel，这和你当前 `minimind` 环境里已经跑通的 `cu130` 方向一致。

```powershell
python -m pip install torch==2.10.0 torchvision==0.25.0 torchaudio==2.10.0 --index-url https://download.pytorch.org/whl/cu130
```

### 5. 安装当前项目需要的核心依赖

这一步先装“当前阶段足够用”的最小集合，不一次把 UI / API 全装满：

```powershell
python -m pip install "transformers==4.57.1" "datasets==4.0.0" "accelerate==1.11.0" "peft==0.18.1" "trl==0.24.0" "huggingface_hub==0.36.2" "pyyaml>=6,<7" "sentencepiece" "tiktoken" "safetensors" "einops" "numpy" "pandas" "scipy" "omegaconf" "packaging" "protobuf" "pydantic" "matplotlib" "fire" "tyro<0.9.0"
```

如果后面要用 LlamaFactory 的 WebUI / API，再补这些：

```powershell
python -m pip install gradio uvicorn fastapi sse-starlette av torchdata
```

### 6. 验证 GPU PyTorch 是否正常

```powershell
python -c "import torch; print(torch.__version__); print(torch.cuda.is_available()); print(torch.version.cuda); print(torch.cuda.device_count())"
```

预期至少要看到：

- `torch.cuda.is_available()` 为 `True`
- `torch.version.cuda` 不是 `None`

### 7. 验证训练相关依赖是否齐全

```powershell
python -c "import transformers, datasets, accelerate, peft, trl; print(transformers.__version__, datasets.__version__, accelerate.__version__, peft.__version__, trl.__version__)"
```

### 8. 验证本地模型加载

```powershell
python src/inference/load_local_model.py --model-path "models/Qwen3-4B-Instruct-2507" --max-new-tokens 16
```

### 9. 运行 LlamaFactory 的 smoke SFT

```powershell
$env:PYTHONPATH = "C:/Users/haolin6/Desktop/new project/repos/LlamaFactory/src"
python -m llamafactory.cli train configs/llamafactory/qwen3_doc2dial_studentaid_lora_sft_smoke.yaml
```

### 10. smoke 成功后，运行正式小规模 SFT

```powershell
$env:PYTHONPATH = "C:/Users/haolin6/Desktop/new project/repos/LlamaFactory/src"
python -m llamafactory.cli train configs/llamafactory/qwen3_doc2dial_studentaid_lora_sft.yaml
```

## 迁移顺序

推荐按下面顺序做，不要一上来就把 3.10 环境删掉：

1. 创建 `new project` 新环境
2. 先装 CUDA 版 PyTorch
3. 再装训练依赖
4. 先验证 `load_local_model.py`
5. 再跑 LlamaFactory smoke SFT
6. smoke 没问题后，再把 `build_doc2dial_seed.py`、`export_doc2dial_train_zh.py`、`export_doc2dial_sft_messages.py` 在新环境下各跑一次
7. 如果这些都正常，再把“后续所有步骤”统一到 `new project`
8. 最后再考虑是否停用 `minimind`

## 哪些旧步骤迁到新环境后最可能直接 work

下面这些大概率直接可用：

- `scripts/build_doc2dial_seed.py`
- `scripts/export_doc2dial_train_zh.py`
- `scripts/export_doc2dial_sft_messages.py`
- `src/eval/eval_runner.py`

下面这些在装好 CUDA torch 后也应该 work：

- `src/inference/load_local_model.py`
- `scripts/translate_doc2dial_seed.py`
- `python -m llamafactory.cli train ...`

## 迁移时的风险点

### 1. 带空格的环境路径

因为你要求环境叫 `new project`，所以所有激活和命令都要注意引号。

### 2. 重新生成结果时的微小差异

如果你用新环境重新跑翻译或生成脚本，结果可能和旧环境略有不同。这不是旧结果失效，而是库版本变化导致的可接受差异。

### 3. 当前不要删除 3.10 环境

在 `new project` 完成以下三个验证前，不建议删：

- 本地模型加载成功
- smoke SFT 成功启动
- 至少一个旧数据处理脚本在新环境跑通

## 最终建议

可以统一，但要统一到“新的 3.13 CUDA 环境”，而不是当前默认的 3.13 CPU 环境。

最稳路线是：

1. 建立 `C:\Users\haolin6\anaconda3\envs\new project`
2. 先把这个环境打造成可用 GPU 的训练环境
3. 等 smoke SFT 成功后，再把后续工作全部切过去
