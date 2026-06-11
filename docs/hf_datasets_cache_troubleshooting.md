# HF Datasets 卡住问题排查与应对

## 适用场景

当你在本地用 `LlamaFactory` 或 `datasets.load_dataset(...)` 读取训练数据时，出现下面这种现象：

- 日志停在 `Loading dataset ...`
- 很长时间不进入训练 step
- CPU 和 GPU 占用都很低
- 没有 checkpoint、没有输出目录，或者训练进程很快退出

这份文档记录的是本项目里已经真实复现并解决过的一次问题，后面再遇到同类现象可以直接复用。

## 这次的真实结论

这次卡住的**主要原因不是**：

- 不是 GPU 没调到
- 不是 CUDA 环境坏了
- 不是 `Qwen3-4B` 模型加载有问题
- 不是 `messages.jsonl` 数据脏了
- 也不是 `Python 3.13` 专属兼容性问题

这次的**真实根因**是：

**Hugging Face `datasets` 的全局 cache 目录发生了污染/冲突，导致本地数据集在读取和 Arrow/cache 构建阶段卡住。**

## 这次是怎么确认根因的

### 1. 先排除 GPU / 模型问题

在 `new_project` 环境里单独跑：

```powershell
python src/inference/load_local_model.py --model-path "models/Qwen3-4B-Instruct-2507" --max-new-tokens 8
```

结果：

- 模型几秒内正常加载
- GPU 可以正常被占用

所以模型和 CUDA 链路没有问题。

### 2. 再排除数据脏问题

对 `data/processed/sft/sft_grounded_doc2dial_studentaid_messages.jsonl` 做了逐行检查，结果是：

- `160` 条样本
- `0` 条 JSON 解析错误
- 顶层 schema 完全一致
- `messages` 内部 schema 完全一致
- 每条都是固定 `system / user / assistant`
- `content` 全部是字符串

所以这份数据本身是干净的。

### 3. 再排除 Python 版本问题

单独创建了一个 `Python 3.11` 探针环境，最小化安装 `datasets` 相关依赖后复现同样实验。

结果：

- `3.11` 里依旧会卡
- 所以不是 `Python 3.13` 单点兼容问题

### 4. 最终确认是 cache 问题

当使用默认全局缓存目录时，`load_dataset('json', ...)` 和 `load_dataset('parquet', ...)` 都会卡。

但当显式指定项目内独立缓存目录时，例如：

```powershell
$env:HF_DATASETS_CACHE = "C:/Users/haolin6/Desktop/new project/.cache/hf_datasets"
```

读取立刻恢复正常：

- `5` 行 `jsonl` 可以秒读
- `160` 条 `parquet` 可以秒读
- `LlamaFactory` 训练也能正常进入 step

这就说明：**问题在默认全局 cache，而不是数据本体。**

## 典型症状

如果后面你又看到下面这些现象，优先怀疑 `HF datasets` cache：

- 日志长期停在 `Loading dataset ...`
- `nvidia-smi` 里几乎看不到训练进程持续占用 GPU
- CPU 也不高
- 训练还没开始 step 就卡住
- 数据文件很小，但 `datasets.load_dataset(...)` 还是异常慢
- 换成更小子集、甚至 5 行样本仍然卡

## 快速排查顺序

建议按这个顺序查，最快。

### 1. 先看训练是不是根本没进 step

如果日志只停在：

```text
Loading dataset ...
```

而没有出现：

- `Running tokenizer on dataset`
- `Running training`
- `Total optimization steps`

那就说明问题在训练前的数据读取阶段。

### 2. 单独验证模型加载

```powershell
python src/inference/load_local_model.py --model-path "models/Qwen3-4B-Instruct-2507" --max-new-tokens 8
```

如果这一步正常，说明：

- 模型没坏
- CUDA 没坏
- GPU 不是根因

### 3. 单独验证数据文件本身

逐行检查 JSON 是否可解析，并检查 schema 是否统一。

最低限度要确认：

- 每行都能 `json.loads`
- 顶层字段一致
- `messages` 一直是 `list`
- 每个 message 都有统一的 `role` / `content`
- `content` 一直是字符串

### 4. 先用独立 cache 再试，不要先删全局 cache

最优先的试法不是直接删除用户目录，而是先隔离。

```powershell
$env:HF_DATASETS_CACHE = "C:/Users/haolin6/Desktop/new project/.cache/hf_datasets"
```

如果一隔离就恢复正常，基本就能确认是全局 cache 冲突。

## 最有效的应对方案

### 方案一：固定使用项目内独立 `HF_DATASETS_CACHE`

这是这次已经验证成功的主方案。

在训练前固定加：

```powershell
$env:PYTHONPATH = "C:/Users/haolin6/Desktop/new project/repos/LlamaFactory/src"
$env:HF_DATASETS_CACHE = "C:/Users/haolin6/Desktop/new project/.cache/hf_datasets"
python -m llamafactory.cli train configs/llamafactory/qwen3_doc2dial_studentaid_lora_sft.yaml
```

优点：

- 不影响系统全局 Hugging Face 缓存
- 不需要删用户目录
- 可重复、可控、最适合项目开发

### 方案二：给不同实验使用不同 cache 目录

如果你后面会频繁切换：

- 不同 Python 环境
- 不同 `datasets` 版本
- 不同数据格式

可以按实验名拆缓存目录，比如：

```powershell
$env:HF_DATASETS_CACHE = "C:/Users/haolin6/Desktop/new project/.cache/hf_datasets_doc2dial"
```

这样能进一步减少冲突。

### 方案三：必要时再清理全局 cache

只有在确认全局 cache 已经明显异常、而且你知道自己在做什么的情况下，再考虑清理：

```text
C:\Users\haolin6\.cache\huggingface\datasets
```

注意：

- 不建议第一步就删
- 这可能影响你机器上别的 Hugging Face 数据集缓存

## 本项目里已经落地的修复

这次修法已经写进项目里，后续直接复用即可。

### 1. 运行说明里已加入独立 cache

文件：

`docs/day4_sft_runbook.md`

### 2. smoke 训练脚本已固定独立 cache

文件：

`scripts/run_doc2dial_smoke_sft.ps1`

## 下次再遇到时，直接照这个最短流程走

1. 看日志是不是停在 `Loading dataset ...`
2. 单独跑 `load_local_model.py`，先排除 GPU/模型问题
3. 检查数据文件是否 schema 一致
4. **立刻改用项目内 `HF_DATASETS_CACHE`**
5. 再跑一次训练
6. 如果恢复正常，再判断是否需要清理全局 cache

## 一句话总结

当训练长期卡在 `Loading dataset ...`、而 CPU/GPU 都很低时，**优先怀疑 `HF datasets` 的全局 cache 冲突**，不要先怀疑显卡，也不要先怀疑模型。  
这次项目里验证过的最稳修法是：**显式把 `HF_DATASETS_CACHE` 指到项目目录内的独立缓存路径。**
