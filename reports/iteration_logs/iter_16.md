# Iteration 16：人工质量审查包与 Rubric

## 1. 本轮目标

本轮选择 backlog 中的 P1 缺口：人工偏好或更大规模自然问法质量审查未建立。

目标是建立人工审查协议和 review pack，而不是伪造已经完成的人工评测结论。

## 2. 为什么这一轮值得先做

自动评测已经覆盖了 routed-agent teaching、boundary、paraphrase 和 `langchain + local-model` 结构指标，但自动指标不能完全判断：

- 回答是否真的被引用证据支持。
- 澄清问题是否问到了最关键条件。
- fallback 是否足够明确且不过度拒答。
- answer quality 是否达到面试 demo 级别。

因此需要补一层人工质量审查入口，作为后续从 automatic eval 走向 manual audit 的桥。

## 3. 本轮调整了什么

- 新增 `src/eval/build_manual_review_pack.py`
- 新增 `docs/manual_quality_review_protocol.md`
- 生成 `reports/manual_quality_review_pack_v1.csv`
- 生成 `reports/manual_quality_review_pack_v1.md`
- 更新 `docs/verification_matrix.md`
- 更新 `docs/interview_gap_backlog.md`
- 更新 `docs/project_handbook.md`
- 更新 `README.md`
- 更新 `reports/interview/README.md`
- 更新 `reports/interview/面试Q&A.md`

## 4. 生成命令

```powershell
.venv_full_ml_cleanroom\Scripts\python.exe -m src.eval.build_manual_review_pack --cases data\eval\agent_dialogue_local_model_quality_v1.jsonl data\eval\agent_dialogue_boundary_paraphrase_v1.jsonl --predictions reports\agent_dialogue_local_model_quality_v1_langchain_local_model_predictions.jsonl reports\agent_dialogue_boundary_paraphrase_v1_predictions.jsonl --output-csv reports\manual_quality_review_pack_v1.csv --report-out reports\manual_quality_review_pack_v1.md
```

输出：

- `wrote 48 rows to reports\manual_quality_review_pack_v1.csv`
- `wrote report to reports\manual_quality_review_pack_v1.md`

## 5. 这一步对应的学习/面试要点

- 自动评测可以作为回归 gate，但不能替代人工质量审查。
- 人工审查要先定义 rubric，再填 label，不能事后按结果编口径。
- reviewer 字段没填之前，只能 claim “review pack 已建立”，不能 claim “人工偏好评测已完成”。
- 质量维度固定为 groundedness、citation support、clarification/refusal、domain routing。

## 6. 还差什么

本轮关闭的是“人工审查入口未建立”，但没有关闭“人工审查标签已完成”：

- 还需要真实人工填写 `reports/manual_quality_review_pack_v1.csv` 中的 reviewer 字段。
- 还需要根据人工标签计算 pass rate。
- 还需要把人工结果写入验证矩阵，才能升级为 `verified` human-review claim。

## 7. 自审结论

本轮没有新增模型能力，也没有提高任何自动指标。它的价值是把质量审查从“自动脚本全绿”推进到“可人工审查、可追溯、可计算”的状态。

验证矩阵必须保持 `partial`，否则会把准备好的 review pack 误说成已经完成的人工评测。
