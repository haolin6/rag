# Day5 Preference DPO 运行说明

## 目标

把 `preference_data_v2.jsonl` 转成 `LlamaFactory` 可直接读取的 pairwise 数据，
并在当前 `Qwen3-4B-Instruct-2507` 底座上跑一轮最小偏好对齐实验。

## 本次使用的输入

- 模型：`C:/Users/haolin6/Desktop/new project/models/Qwen3-4B-Instruct-2507`
- 偏好源数据：`C:/Users/haolin6/Desktop/new project/data/preference/preference_data_v2.jsonl`
- 导出后的 DPO 数据：`C:/Users/haolin6/Desktop/new project/data/preference/preference_data_v2_dpo_openai.jsonl`
- 数据注册目录：`C:/Users/haolin6/Desktop/new project/data/llamafactory`

## 配置文件

- 冒烟配置：`C:/Users/haolin6/Desktop/new project/configs/llamafactory/qwen3_preference_dpo_smoke.yaml`
- 正式小规模配置：`C:/Users/haolin6/Desktop/new project/configs/llamafactory/qwen3_preference_dpo.yaml`

## 数据格式说明

- 训练阶段使用 `stage: dpo`
- 数据采用 `openai` ranking 格式
- `messages` 里只保留：
  - 统一 system prompt
  - 一个整合后的 user turn
- `chosen` / `rejected` 都导出成 `assistant` message dict

这样做的原因是当前 `preference_data_v2` 的 `dialog_history` 结构不完全统一，
把 history、knowledge、query 合成到一个 user turn 更稳，也更容易直接跑 pairwise 训练。

## 环境说明

- 建议继续使用 `new_project` 环境
- 建议固定：
  - `PYTHONPATH=C:/Users/haolin6/Desktop/new project/repos/LlamaFactory/src`
  - `HF_DATASETS_CACHE=C:/Users/haolin6/Desktop/new project/.cache/hf_datasets`

当前这套配置默认不显式指定 `ref_model`。
在 `LlamaFactory` 的 LoRA DPO 路径里，这样会使用“同一个底座 + 可训练 adapter”的方式处理参考项，
比额外加载一个完整参考模型更省显存。

## 推荐启动顺序

1. 先导出 DPO 数据
2. 再跑 smoke 配置
3. smoke 成功后跑正式配置
4. 训练完成后，把结果同步进 `reports/training_progress.md`

## 导出命令

在项目根目录执行：

```powershell
C:\Users\haolin6\anaconda3\envs\new_project\python.exe scripts/export_preference_data_v2_dpo.py
```

## 训练命令

### smoke

```powershell
$env:PYTHONPATH = "C:/Users/haolin6/Desktop/new project/repos/LlamaFactory/src"
$env:HF_DATASETS_CACHE = "C:/Users/haolin6/Desktop/new project/.cache/hf_datasets"
C:\Users\haolin6\anaconda3\envs\new_project\python.exe -m llamafactory.cli train configs/llamafactory/qwen3_preference_dpo_smoke.yaml
```

### 正式小规模

```powershell
$env:PYTHONPATH = "C:/Users/haolin6/Desktop/new project/repos/LlamaFactory/src"
$env:HF_DATASETS_CACHE = "C:/Users/haolin6/Desktop/new project/.cache/hf_datasets"
C:\Users\haolin6\anaconda3\envs\new_project\python.exe -m llamafactory.cli train configs/llamafactory/qwen3_preference_dpo.yaml
```

## 预期输出

- `saves/qwen3-4b/preference-dpo-v2-smoke`
- `saves/qwen3-4b/preference-dpo-v2`

## 训练后记录

建议训练后追加到滚动进度文档：

```powershell
C:\Users\haolin6\anaconda3\envs\new_project\python.exe scripts/update_training_progress.py `
  --report-path reports/training_progress.md `
  --experiment-id preference-dpo-v2 `
  --experiment-title "Preference Data v2 首轮 DPO" `
  --train-config configs/llamafactory/qwen3_preference_dpo.yaml `
  --train-results saves/qwen3-4b/preference-dpo-v2/train_results.json `
  --eval-results saves/qwen3-4b/preference-dpo-v2/eval_results.json `
  --trainer-state saves/qwen3-4b/preference-dpo-v2/trainer_state.json `
  --detailed-report reports/preference_dpo_v2_summary.md
```
