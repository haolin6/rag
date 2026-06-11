# Day4 最小 SFT 运行说明

## 目的

这一步用 `studentaid` domain 的 `messages` 样本先跑通一个最小 SFT 闭环，先验证：

- 数据注册是否正确
- LlamaFactory 是否能正确读取本地数据
- Qwen3-4B LoRA 微调是否能在当前机器上启动

## 本次使用的输入

- 模型：`C:/Users/haolin6/Desktop/new project/models/Qwen3-4B-Instruct-2507`
- 数据注册目录：`C:/Users/haolin6/Desktop/new project/data/llamafactory`
- SFT 数据：`C:/Users/haolin6/Desktop/new project/data/processed/sft/sft_grounded_doc2dial_studentaid_messages.jsonl`

## 配置文件

- 启动冒烟：`C:/Users/haolin6/Desktop/new project/configs/llamafactory/qwen3_doc2dial_studentaid_lora_sft_smoke.yaml`
- 正式小规模：`C:/Users/haolin6/Desktop/new project/configs/llamafactory/qwen3_doc2dial_studentaid_lora_sft.yaml`

## 环境注意事项

当前克隆下来的 `LlamaFactory` 版本要求 `Python >= 3.11`。我们之前一直在用的 `minimind` 环境是 `Python 3.10`，不适合作为这一步的训练环境。

建议使用一个单独的 `Python 3.11` 或 `Python 3.13` 环境来跑训练，并安装至少这些依赖：

```text
torch
transformers
datasets
accelerate
peft
trl
pyyaml
```

如果直接从源码运行，需要让 `repos/LlamaFactory/src` 出现在 `PYTHONPATH` 中。

## 推荐启动顺序

1. 先跑 smoke 配置，确认训练能启动。
2. smoke 成功后，再跑正式小规模配置。
3. 训练跑通后，再把知识库整理成检索输入格式，接真正的 retrieval + grounding。

## 参考命令

在项目根目录下执行：

```powershell
$env:PYTHONPATH = "C:/Users/haolin6/Desktop/new project/repos/LlamaFactory/src"
$env:HF_DATASETS_CACHE = "C:/Users/haolin6/Desktop/new project/.cache/hf_datasets"
python -m llamafactory.cli train configs/llamafactory/qwen3_doc2dial_studentaid_lora_sft_smoke.yaml
```

smoke 没问题后：

```powershell
$env:PYTHONPATH = "C:/Users/haolin6/Desktop/new project/repos/LlamaFactory/src"
$env:HF_DATASETS_CACHE = "C:/Users/haolin6/Desktop/new project/.cache/hf_datasets"
python -m llamafactory.cli train configs/llamafactory/qwen3_doc2dial_studentaid_lora_sft.yaml
```

## 当前已定位到的注意事项

在这台机器上，`HF datasets` 的全局缓存目录可能会导致本地 `json/parquet` 数据读取卡住。现象通常是：

- 日志停在 `Loading dataset ...`
- 训练还没进入 step
- CPU 和 GPU 占用都很低

当前已验证的可行修法是：**不要使用全局默认 cache，而是在项目目录里显式指定 `HF_DATASETS_CACHE`。**

推荐固定使用：

```powershell
$env:HF_DATASETS_CACHE = "C:/Users/haolin6/Desktop/new project/.cache/hf_datasets"
```

## 预期结果

- 能看到数据集被正确加载
- 能看到训练 step、loss 和 checkpoint 输出
- 能在 `saves/qwen3-4b/` 下生成 LoRA 权重

## 训练后记录

训练完成后，建议把结果同步到滚动进度文档：

```powershell
python scripts/update_training_progress.py `
  --report-path reports/training_progress.md `
  --experiment-id doc2dial-studentaid-lora-sft `
  --experiment-title "Doc2Dial studentaid 首轮 LoRA SFT" `
  --train-config configs/llamafactory/qwen3_doc2dial_studentaid_lora_sft.yaml `
  --dataset-summary reports/doc2dial_studentaid_summary.md `
  --train-results saves/qwen3-4b/doc2dial-studentaid-lora-sft/train_results.json `
  --eval-results saves/qwen3-4b/doc2dial-studentaid-lora-sft/eval_results.json `
  --trainer-state saves/qwen3-4b/doc2dial-studentaid-lora-sft/trainer_state.json `
  --validation-report reports/lora_grounding_validation.md `
  --detailed-report reports/key_experiment_doc2dial_studentaid_lora_sft.md
```

默认会更新：

- `reports/training_progress.md` 的最新摘要
- 同一实验 ID 对应的实验块；重复执行会覆盖更新，不会无限重复追加
