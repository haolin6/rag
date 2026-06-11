# 向量化消融评测报告 - 2026-05-22

## 结论

本轮新增了可复现的向量化消融评测脚本：

- 脚本路径：`scripts/run_embedding_ablation.py`
- 对照后端：TF-IDF 稀疏向量、句向量稠密向量
- 查询扩展模式：自适应扩展、全量扩展、关闭扩展
- 评测范围：路由、主智能体评测、边界智能体评测、短问题智能体评测、边界检索评测、短问题检索评测

本地句向量模型已经下载到：

- `models/bge-small-zh-v1.5`

运行命令：

```powershell
hf download BAAI/bge-small-zh-v1.5 --local-dir models\bge-small-zh-v1.5
.venv_full_ml_cleanroom\Scripts\python.exe scripts\run_embedding_ablation.py --include-dense --sentence-transformer-model models\bge-small-zh-v1.5 --output-dir reports\goal_embedding_ablation_2026_05_22_dense
```

完整对照结果：

- `reports/goal_embedding_ablation_2026_05_22_dense/summary.csv`

## 关键结果

当前最稳的默认策略仍然是“自适应查询扩展”。

| 后端 | 模式 | 评测集 | 指标 | 结果 |
| --- | --- | --- | --- | ---: |
| `tfidf` | `adaptive` | 路由 | 领域准确率 | `1.0000` |
| `tfidf` | `adaptive` | 边界智能体 | 引用支持率 | `1.0000` |
| `tfidf` | `adaptive` | 短问题智能体 | 任务成功率 | `1.0000` |
| `tfidf` | `adaptive` | 边界检索 | 前 K 条全部来源命中率 | `1.0000` |
| `sentence-transformers` | `adaptive` | 路由 | 领域准确率 | `1.0000` |
| `sentence-transformers` | `adaptive` | 边界智能体 | 引用支持率 | `1.0000` |
| `sentence-transformers` | `adaptive` | 短问题智能体 | 任务成功率 | `1.0000` |
| `sentence-transformers` | `adaptive` | 边界检索 | 前 K 条全部来源命中率 | `1.0000` |

消融结论：

- 句向量 + 自适应扩展在当前小评测集上与 TF-IDF + 自适应扩展打平。
- 当前证据不能说明句向量明显优于 TF-IDF，因此不应贸然替换默认后端。
- 关闭查询扩展时，句向量短问题成功率高于 TF-IDF：`0.8750` 对 `0.3750`。
- 全量查询扩展仍然有风险：两个后端在边界检索上的前 K 条全部来源命中率都会降到 `0.8571`。

## 面试可用说法

可以说：

> 我不只是预留了句向量接口，还下载了本地 `BAAI/bge-small-zh-v1.5` 并跑了同一套路由、智能体和检索消融。结果是句向量 + 自适应扩展和 TF-IDF + 自适应扩展在当前小评测集上打平；句向量在关闭扩展的短问题场景有提升，但没有超过自适应策略。所以我没有为了简历好听直接切默认后端，而是保留 TF-IDF 默认和句向量可配置路径，用评测结果决定是否切换。

不要说：

> 已经证明句向量全面优于 TF-IDF。

## 当前边界

- 句向量模型已经可以本地运行。
- 当前证据不足以支持把句向量设为默认后端。
- 评测集仍然较小；如果要真正切换默认后端，需要补更难的改写样本、跨领域样本和更接近生产的检索样本。
