# RAG Gold Standard 检索评测与三模块改造 Spec

日期：2026-05-27

## 1. 目标

这份 spec 只约束第一阶段工作：基于数据集自带的 gold span 标注，重新建立更客观的 retrieval evaluation，然后围绕三块做对比：

1. chunking：文档怎么切。
2. 粗召回 retrieval：BM25、dense、hybrid RRF 怎么召回。
3. rerank：是否用 lexical / cross-encoder / fused rerank 改善排序。

第一阶段不做以下内容：

- 不改 answer generation。
- 不改 SFT / DPO。
- 不改 tool router。
- 不接 retrieval repair loop。
- 不用 LLM judge 评价最终答案。
- 不把线上运行时的 evidence check 和离线 gold span eval 混在一起。

核心原则：

> 先用数据集自带的 `references.sp_id` 作为 gold standard，证明 chunking、粗召回、rerank 哪个组合真的更容易找回正确证据。只有通过这套离线评测，才考虑默认切换。

## 2. 当前数据边界

当前本地有 Doc2Dial 原始数据：

```text
data/raw/doc2dial/doc2dial_doc.json
data/raw/doc2dial/doc2dial_dial_train.json
data/raw/doc2dial/doc2dial_dial_validation.json
```

Doc2Dial 文档里的证据坐标：

- 文档 span 字段：`id_sp`
- 对话 turn 引用字段：`references[].sp_id`
- 这两个字段可以直接对齐，用来判断某个检索 chunk 是否包含 gold span。

当前验证集统计：

| Doc2Dial domain | validation dialogues | user turns with refs | query_solution with refs |
|---|---:|---:|---:|
| `dmv` | 165 | 1073 | 373 |
| `ssa` | 180 | 1157 | 355 |
| `va` | 185 | 1244 | 302 |
| `studentaid` | 131 | 809 | 210 |
| 合计 | 661 | 4283 | 1240 |

重要边界：

- Doc2Dial 自带 gold span 的领域是 `dmv / ssa / studentaid / va`。
- 当前项目运行域是 `studentaid / ssa / irs / medicare`。
- 两者重合的是 `studentaid / ssa`。
- `irs / medicare` 当前没有 Doc2Dial gold span，不能直接进入严格 gold span eval。
- 如果以后要把 `irs / medicare` 也纳入同等 gold-standard eval，必须先给它们构造稳定的 source span 标注，不能用当前 v1 chunk id 冒充数据集 gold span。

所以第一阶段分两层：

| 层级 | 范围 | 用途 |
|---|---|---|
| Doc2Dial 全量 gold eval | `dmv / ssa / studentaid / va` | 最大化利用数据集自带 gold span，客观比较 chunking / retrieval / rerank。 |
| 项目域 gold eval | `ssa / studentaid` | 和当前项目 RAG 领域直接相关，可作为默认切换的主要依据。 |
| 项目 curated eval | `irs / medicare` | 继续用现有人工/assistant-assisted source-check eval，不称为 Doc2Dial gold-standard eval。 |

## 3. 术语定义

| 名称 | 含义 |
|---|---|
| `id_sp` | Doc2Dial 文档原始 span id。 |
| `sp_id` | Doc2Dial 对话 turn 引用的 gold span id。 |
| `span_ids` | 我们生成 chunk 后记录的原始 `id_sp` 列表。一个 chunk 可以覆盖多个 span。 |
| gold span hit | 检索返回的 chunk 的 `span_ids` 和 case 的 `gold_spans` 有交集。 |
| `span_hit@k` | top-k 里是否至少有一个 chunk 命中 gold span。 |
| `span_hit@1` | 第一条 chunk 是否命中 gold span。 |
| `span_mrr` | gold span 第一次出现的倒数排名平均值，rank=1 得 1，rank=2 得 0.5。 |
| chunking ablation | 固定 retrieval/rerank，只比较不同切分方式。 |
| retrieval ablation | 固定 chunk/rerank，只比较 BM25、dense、hybrid RRF 等粗召回方式。 |
| rerank ablation | 固定 chunk/retrieval，只比较 rerank 方式。 |

## 4. 第一阶段总体流程

```text
Doc2Dial doc + dialogues
-> 构造所有 gold span 可追踪的 chunk variants
-> 从 validation 提取 gold retrieval eval cases
-> 检查每条 gold span 是否能在对应 chunk variant 中找到
-> chunking ablation
-> coarse retrieval ablation
-> rerank ablation
-> 输出 comparison.csv + per-case details
-> 根据验收标准决定是否切换默认配置
```

必须按这个顺序做。不能先调 retrieval/rerank，再回头改 eval 标签。

## 5. 数据集构建 Spec

### 5.1 新增脚本

新增脚本：

```text
scripts/build_doc2dial_gold_retrieval_eval.py
```

输入：

```text
--doc-json data/raw/doc2dial/doc2dial_doc.json
--dial-json data/raw/doc2dial/doc2dial_dial_validation.json
--domains all
--da-filter query_solution
--output-path data/eval/doc2dial_gold_retrieval_validation_v1.jsonl
--audit-path reports/experiments/doc2dial_gold/eval_build_audit.json
```

默认行为：

- 从 validation 抽取 case。
- 默认只取 `role=user`。
- 默认只取存在 `references` 的 turn。
- 默认主评测只取 `da=query_solution`。
- 保留 `dialog_history`，但把是否依赖上下文写成字段，不在第一版里强行删除。
- 每条 case 的 gold span 必须能在同 domain、同 doc_id 的 Doc2Dial document spans 中找到。

### 5.2 Eval Case Schema

每行 JSONL 建议字段：

```json
{
  "id": "doc2dial_validation_studentaid_xxx_turn_5",
  "eval_type": "doc2dial_gold_retrieval",
  "split": "validation",
  "domain": "studentaid",
  "doc_id": "...",
  "dial_id": "...",
  "turn_id": 5,
  "da": "query_solution",
  "query": "...",
  "dialog_history": ["user: ...", "agent: ..."],
  "gold_spans": ["12", "13"],
  "gold_span_labels": ["solution"],
  "gold_source": "doc2dial.references.sp_id",
  "source_basis": "doc2dial_validation",
  "label_method": "dataset_gold_span",
  "case_category": "answerable",
  "is_context_dependent": false,
  "notes": ""
}
```

字段约束：

- `gold_spans` 不能为空。
- `domain` 必须属于 `dmv / ssa / studentaid / va`。
- `doc_id` 必须能在 `doc2dial_doc.json` 对应 domain 下找到。
- `gold_spans` 中每个 span 必须能在文档 spans 的 `id_sp` 中找到。
- 如果 query 是 `yes`、`no`、`okay`、`a` 这类短回复，不进入主 single-turn eval；可以进入 context eval。
- 如果 query 明显依赖上文，必须保留 `dialog_history`，不能用裸 query 评测。

### 5.3 输出数据集

第一版至少输出两套：

```text
data/eval/doc2dial_gold_retrieval_validation_v1.jsonl
data/eval/doc2dial_gold_retrieval_validation_context_v1.jsonl
```

含义：

- `validation_v1`：主评测集，优先 `query_solution`，过滤极短、无意义、无法独立理解的问题。
- `validation_context_v1`：上下文依赖评测集，保留必要 history，用于后续 contextual retrieval。

可选输出：

```text
data/eval/doc2dial_gold_retrieval_dev_v1.jsonl
```

来源可以是 train split，用于调参。validation split 冻结为 heldout，不用于反复调参数。

### 5.4 构建审计报告

每次构建 eval 必须输出 audit：

```text
reports/experiments/doc2dial_gold/eval_build_audit.json
```

至少包含：

```json
{
  "source_dial_json": "data/raw/doc2dial/doc2dial_dial_validation.json",
  "source_doc_json": "data/raw/doc2dial/doc2dial_doc.json",
  "domains": ["dmv", "ssa", "studentaid", "va"],
  "total_user_turns_with_refs": 4283,
  "query_solution_with_refs": 1240,
  "kept_main_eval_count": 0,
  "kept_context_eval_count": 0,
  "dropped_short_reply_count": 0,
  "dropped_missing_doc_count": 0,
  "dropped_missing_span_count": 0,
  "by_domain": {}
}
```

验收标准：

- 构建脚本能重复运行，输出稳定。
- audit 中 dropped case 必须有原因。
- validation 主评测集冻结后，不因为某个 retrieval 方法失败而改标签。

## 6. Chunking 改造 Spec

### 6.1 目标

构造多套可比较的 chunk variants，并且每个 chunk 都必须保留 `span_ids`。这样不同 chunking 方法都能用同一套 gold span eval 客观比较。

### 6.2 新增或扩展脚本

当前已有：

```text
scripts/build_doc2dial_semantic_chunks.py
scripts/postprocess_semantic_chunks.py
```

第一阶段建议扩展或新增：

```text
scripts/build_doc2dial_gold_chunks.py
```

支持：

```text
--doc-json data/raw/doc2dial/doc2dial_doc.json
--domains all
--variant span_atomic | section_small | section_medium
--output-root data/knowledge/doc2dial_gold
--audit-path reports/experiments/doc2dial_gold/chunk_build_audit.json
```

### 6.3 Chunk Variants

第一阶段至少比较三种：

| variant | 切法 | 用途 |
|---|---|---|
| `span_atomic` | 每个非 heading span 单独一个 chunk，`span_ids=[id_sp]` | gold 对齐最干净，作为评测 sanity check，不一定适合最终生成。 |
| `section_small` | 同一 section 内按 span 顺序合并，较小 token 上限，例如 140-220 token | 更接近可引用证据块，适合作为默认候选。 |
| `section_medium` | 同一 section 内按 span 顺序合并，较大 token 上限，例如 400-600 token | 当前 semantic v2 思路的对照，覆盖更全但可能噪声更大。 |

后续可以加：

| variant | 说明 |
|---|---|
| `section_small_overlap` | 保留 whole-span overlap，避免边界切断。 |
| `parent_child` | 小 chunk 检索，父 section 供生成。第一阶段不做。 |

### 6.4 Chunk Schema

每行 JSONL 必须包含：

```json
{
  "chunk_id": "doc2dial_studentaid_xxx_0001",
  "domain": "studentaid",
  "doc_id": "...",
  "title": "...",
  "section": "...",
  "source": "IBM/doc2dial#...",
  "content": "...",
  "tags": ["section", "title"],
  "chunk_type": "doc2dial_section_span_group",
  "span_ids": ["12", "13"],
  "chunk_version": "section_small_v1",
  "char_count": 0,
  "token_count_estimate": 0
}
```

硬约束：

- `span_ids` 不能为空，除非 chunk 是纯 heading；第一阶段建议不输出纯 heading chunk。
- 同一个 chunk 内的 `span_ids` 必须来自同一 `doc_id`。
- 不允许跨 document 合并。
- 不允许跨 domain 合并。
- 默认不跨 section 合并；如果 overlap 跨 section，必须记录原因，第一阶段不建议。
- overlap 只能以完整 span 为单位，不能切半个 span 后让 `span_ids` 失真。
- 清洗时不能默默删除 gold span。如果删除某个 span，必须在 audit 里记录，并在 eval case 构建时排除或标记。

### 6.5 输出路径

建议使用独立路径，不污染当前 production demo 的 `data/knowledge/{domain}/chunks_v1.jsonl`：

```text
data/knowledge/doc2dial_gold/dmv/chunks_span_atomic_v1.jsonl
data/knowledge/doc2dial_gold/dmv/chunks_section_small_v1.jsonl
data/knowledge/doc2dial_gold/dmv/chunks_section_medium_v1.jsonl

data/knowledge/doc2dial_gold/ssa/...
data/knowledge/doc2dial_gold/studentaid/...
data/knowledge/doc2dial_gold/va/...
```

如果要给当前项目域复用，可以后续再把 `ssa / studentaid` 的最优 variant 复制或配置到：

```text
data/knowledge/ssa/chunks_doc2dial_gold_selected.jsonl
data/knowledge/studentaid/chunks_doc2dial_gold_selected.jsonl
```

但第一阶段不要直接覆盖现有默认文件。

### 6.6 Chunking Eval

新增 runner：

```text
src/eval/doc2dial_gold_chunk_ablation_runner.py
```

评测方式：

- 使用同一份 `doc2dial_gold_retrieval_validation_v1.jsonl`。
- 固定 retrieval：建议先用 `hybrid_rrf`。
- 固定 rerank：`none`。
- 分别加载 `span_atomic / section_small / section_medium`。
- 检查 gold span 是否能被对应 chunk variant 覆盖。

指标：

| 指标 | 含义 |
|---|---|
| `gold_span_chunk_coverage` | eval 中的 gold span 是否至少存在于一个 chunk。 |
| `span_hit@1` | top1 是否包含 gold span。 |
| `span_hit@5` | top5 是否包含 gold span。 |
| `span_hit@20` | top20 是否包含 gold span。 |
| `span_mrr` | gold span 第一次出现的倒数排名。 |
| `avg_chunk_tokens` | 平均 chunk 长度。 |
| `p95_chunk_tokens` | 95 分位 chunk 长度。 |
| `too_short_chunk_rate` | 过短 chunk 比例。 |
| `gold_span_dropped_count` | 被清洗丢掉的 gold span 数。 |

验收标准：

- `gold_span_chunk_coverage` 必须接近 1.0；如果低于 1.0，必须列出缺失 span 和原因。
- 任何 chunk variant 如果删除 gold span，不能作为默认候选。
- `span_atomic` 应作为 sanity check。如果它都无法高覆盖，说明 eval 构建或匹配逻辑有问题。
- 默认候选优先看 `section_small` 和 `section_medium` 的 `span_hit@20`、`span_hit@1`、`span_mrr`。
- 不能只因为平均 chunk 更短就切换；必须看 gold span retrieval 指标。

## 7. 粗召回 Retrieval 改造 Spec

### 7.1 当前机制

当前 hybrid 粗召回逻辑：

```text
BM25 top bm25_candidate_k
Dense top dense_candidate_k
-> union 去重
-> RRF 排序
-> 截断到 retrieval_top_k
```

当前默认大致是：

```text
bm25_candidate_k = 20
dense_candidate_k = 20
retrieval_top_k = 20
rrf_rank_constant = 60
```

### 7.2 目标

比较以下粗召回方法在 gold span eval 上的效果：

| variant | 说明 |
|---|---|
| `tfidf` | 当前轻量 baseline。 |
| `bm25_only` | 只走 BM25。 |
| `dense_only` | 只走 dense embedding。 |
| `hybrid_rrf` | BM25 + dense，RRF 融合。 |

### 7.3 修改要求

当前已有部分 retrieval ablation。第一阶段需要新增或扩展成 Doc2Dial gold 版本：

```text
src/eval/doc2dial_gold_retrieval_ablation_runner.py
```

必须支持参数：

```text
--cases data/eval/doc2dial_gold_retrieval_validation_v1.jsonl
--domain-config-dir configs/domains_doc2dial_gold
--chunk-variant section_small
--variants tfidf bm25_only dense_only hybrid_rrf
--top-k 20
--bm25-candidate-k 20
--dense-candidate-k 20
--rrf-rank-constant 60
--rerank-backend none
--output-dir reports/experiments/doc2dial_gold/retrieval_ablation
```

如果当前 `DomainSpec` 的 candidate 参数只能来自 YAML，runner 可以先生成临时 spec 或用 `replace(spec, ...)` 注入参数，不要为了 eval 修改生产 YAML。

### 7.4 指标

必须输出：

```text
span_hit@1
span_hit@5
span_hit@10
span_hit@20
span_mrr
doc_hit@1
doc_hit@20
wrong_doc_top1_rate
empty_result_rate
avg_latency_ms
p95_latency_ms
```

必须分桶：

```text
by_domain
by_da
by_has_dialog_history
```

每条 detail 必须包含：

```json
{
  "id": "...",
  "domain": "...",
  "query": "...",
  "gold_spans": ["..."],
  "matched_rank": 3,
  "top_hits": [
    {
      "chunk_id": "...",
      "doc_id": "...",
      "span_ids": ["..."],
      "score": 0.8,
      "retrieval_backend": "hybrid_rrf",
      "score_components": {
        "bm25_rank": 2,
        "dense_rank": 5,
        "rrf_score": 0.03
      }
    }
  ]
}
```

### 7.5 验收标准

默认切换标准：

- `hybrid_rrf` 的 `span_hit@20` 不能低于 `bm25_only` 和 `dense_only` 的最好值。
- `hybrid_rrf` 的 `span_mrr` 应该不低于单路 baseline，或者至少在 `span_hit@20` 持平时有明确 tradeoff 说明。
- 如果 `dense_only` 在某些 domain 明显更好，不能直接全域切 hybrid；要按 domain 分析。
- 如果 BM25 对专有词、表格词、政策名更稳定，要在报告里保留这个结论。
- 如果增加 candidate_k 显著增加 latency，但 `span_hit@20` 没提升，不切换。

禁止事项：

- 不因为 retrieval ablation 结果改 gold label。
- 不在同一次修改里改 chunking 和 rerank。
- 不用 answer-level 指标替代 retrieval 指标。
- 不把 cross-encoder 打分混进粗召回比较。

## 8. Rerank 改造 Spec

### 8.1 目标

在固定 chunk variant 和固定粗召回方法后，比较 rerank 是否能把 gold span 排得更靠前。

Rerank 不负责扩大候选池，除非 runner 明确配置更大的 retrieval candidate pool。

### 8.2 对比 variants

| variant | 说明 |
|---|---|
| `none` | 不 rerank，保留粗召回顺序。 |
| `lexical` | 规则/词面 rerank。 |
| `cross_encoder_raw` / `cross-encoder` | cross-encoder 分数主导排序。 |
| `cross_encoder_top10` | 只重排前 10，tail 保留。 |
| `cross_encoder_fused` | cross-encoder score 与原始 retrieval score 加权。 |

### 8.3 修改要求

新增或扩展：

```text
src/eval/doc2dial_gold_rerank_ablation_runner.py
```

必须支持：

```text
--cases data/eval/doc2dial_gold_retrieval_validation_v1.jsonl
--domain-config-dir configs/domains_doc2dial_gold
--chunk-variant section_small
--retrieval-variant hybrid_rrf
--variants none lexical cross-encoder cross_encoder_top10 cross_encoder_fused
--cross-encoder-model models/bge-reranker-base
--cross-encoder-top-n 10
--cross-encoder-fusion-weight 0.6
--top-k 20
--output-dir reports/experiments/doc2dial_gold/rerank_ablation
```

### 8.4 指标

Rerank 主要看排序质量：

```text
span_hit@1
span_hit@5
span_hit@20
span_mrr
rerank_changed_top1_rate
rerank_promoted_gold_count
rerank_demoted_gold_count
avg_latency_ms
p95_latency_ms
```

解释：

- `span_hit@20` 理论上不应该因为 rerank 降低，因为 rerank 只是重排同一批候选；如果降低，说明 runner 截断、top_n 或候选传递逻辑有问题。
- `span_hit@1` 和 `span_mrr` 是 rerank 最重要指标。
- `latency` 必须单独报告，cross-encoder 很可能比粗召回慢。

### 8.5 验收标准

默认切换标准：

- `cross_encoder_fused` 或其他 rerank variant 必须让 `span_hit@1` 或 `span_mrr` 稳定高于 `none`。
- `span_hit@20` 不能下降。
- latency 必须可接受；如果效果只提升很小但延迟明显增加，不切默认。
- 如果 raw cross-encoder 把 gold span 从 top1 降下去，必须保留失败 case，不能只看平均值。
- 如果 `cross_encoder_fused` 比 raw 更稳，优先考虑 fused，不优先 raw。

禁止事项：

- 不用 cross-encoder score 单独做 no-evidence 判断。
- 不把 cross-encoder sigmoid 分数解释成概率。
- 不因为 rerank 结果不好而改 chunking 或 eval label。

## 9. 配置隔离 Spec

第一阶段必须隔离实验配置，不直接改当前 runtime 默认。

新增：

```text
configs/domains_doc2dial_gold/dmv.yaml
configs/domains_doc2dial_gold/ssa.yaml
configs/domains_doc2dial_gold/studentaid.yaml
configs/domains_doc2dial_gold/va.yaml
```

这些 config 只用于 eval runner。

示例：

```yaml
domain_id: studentaid
display_name: Doc2Dial StudentAid
description: Doc2Dial gold-span retrieval eval domain.
knowledge_source_paths:
  - data/knowledge/doc2dial_gold/studentaid/chunks_section_small_v1.jsonl
retrieval_top_k: 20
bm25_candidate_k: 20
dense_candidate_k: 20
rrf_rank_constant: 60
min_retrieval_score: 0.0
allowed_tools:
  - retrieve_knowledge
system_prompt_template: ""
```

约束：

- 不修改 `configs/runtime/default.yaml`。
- 不覆盖 `configs/domains/*.yaml`。
- 不覆盖 `data/knowledge/*/chunks_v1.jsonl`。
- 所有 ablation 都通过 `--domain-config-dir configs/domains_doc2dial_gold` 指向实验配置。

## 10. 测试 Spec

### 10.1 Unit Tests

新增或扩展：

```text
tests/test_doc2dial_gold_eval_build.py
tests/test_doc2dial_gold_chunking.py
tests/test_doc2dial_gold_metrics.py
```

必须覆盖：

1. eval builder 能从 synthetic dialogue 中提取 `gold_spans`。
2. eval builder 会拒绝找不到 doc/span 的 case。
3. chunk builder 保留 `span_ids`。
4. section chunk 不跨 doc、不跨 domain。
5. gold span matcher 使用 `span_ids` 交集判断命中。
6. 多 gold span 只要命中任意一个就算 span hit。
7. `span_mrr` 计算正确。
8. rerank 不应改变候选集合，只改变顺序。

### 10.2 Smoke Commands

实现后建议命令：

```powershell
.venv_full_ml_cleanroom\Scripts\python.exe scripts\build_doc2dial_gold_chunks.py --doc-json data\raw\doc2dial\doc2dial_doc.json --domains all --variant span_atomic --output-root data\knowledge\doc2dial_gold --audit-path reports\experiments\doc2dial_gold\chunk_span_atomic_audit.json

.venv_full_ml_cleanroom\Scripts\python.exe scripts\build_doc2dial_gold_chunks.py --doc-json data\raw\doc2dial\doc2dial_doc.json --domains all --variant section_small --output-root data\knowledge\doc2dial_gold --audit-path reports\experiments\doc2dial_gold\chunk_section_small_audit.json

.venv_full_ml_cleanroom\Scripts\python.exe scripts\build_doc2dial_gold_retrieval_eval.py --doc-json data\raw\doc2dial\doc2dial_doc.json --dial-json data\raw\doc2dial\doc2dial_dial_validation.json --domains all --da-filter query_solution --output-path data\eval\doc2dial_gold_retrieval_validation_v1.jsonl --audit-path reports\experiments\doc2dial_gold\eval_build_audit.json

.venv_full_ml_cleanroom\Scripts\python.exe -m src.eval.doc2dial_gold_chunk_ablation_runner --cases data\eval\doc2dial_gold_retrieval_validation_v1.jsonl --domain-config-dir configs\domains_doc2dial_gold --variants span_atomic section_small section_medium --output-dir reports\experiments\doc2dial_gold\chunk_ablation

.venv_full_ml_cleanroom\Scripts\python.exe -m src.eval.doc2dial_gold_retrieval_ablation_runner --cases data\eval\doc2dial_gold_retrieval_validation_v1.jsonl --domain-config-dir configs\domains_doc2dial_gold --chunk-variant section_small --variants tfidf bm25_only dense_only hybrid_rrf --rerank-backend none --output-dir reports\experiments\doc2dial_gold\retrieval_ablation

.venv_full_ml_cleanroom\Scripts\python.exe -m src.eval.doc2dial_gold_rerank_ablation_runner --cases data\eval\doc2dial_gold_retrieval_validation_v1.jsonl --domain-config-dir configs\domains_doc2dial_gold --chunk-variant section_small --retrieval-variant hybrid_rrf --variants none lexical cross-encoder cross_encoder_top10 cross_encoder_fused --output-dir reports\experiments\doc2dial_gold\rerank_ablation

.venv_full_ml_cleanroom\Scripts\python.exe -m unittest tests.test_doc2dial_gold_eval_build tests.test_doc2dial_gold_chunking tests.test_doc2dial_gold_metrics tests.test_semantic_chunking tests.test_hybrid_retriever
```

如果某些脚本还没实现，对应命令必须在实现后再作为验收命令执行。

## 11. 报告输出 Spec

每个 ablation 必须输出三类文件：

```text
comparison.csv
*_details.jsonl
*_predictions.jsonl
```

推荐目录：

```text
reports/experiments/doc2dial_gold/chunk_ablation/
reports/experiments/doc2dial_gold/retrieval_ablation/
reports/experiments/doc2dial_gold/rerank_ablation/
```

`comparison.csv` 至少包含：

```text
variant
case_count
span_hit_at_1
span_hit_at_5
span_hit_at_10
span_hit_at_20
span_mrr
doc_hit_at_20
avg_latency_ms
p95_latency_ms
```

每个 detail 必须能回答：

1. 这个 case 的 gold span 是什么。
2. top hits 是哪些。
3. 哪一条命中了 gold span。
4. 如果没命中，是不是 doc 错了、span 错了、还是没有召回。
5. BM25/dense/RRF/cross-encoder 的分数或 rank 是什么。

## 12. 决策规则

默认切换必须按模块逐步决策。

### 12.1 Chunking 决策

可以切换 chunking 的条件：

- 新 chunk variant 的 `gold_span_chunk_coverage` 达标。
- `span_hit@20` 不低于旧 variant。
- `span_hit@1` 或 `span_mrr` 有提升，或者 chunk 质量明显更适合引用。
- 失败 case 已审计，不是因为 gold span 被清洗掉。

不能切换的情况：

- gold span coverage 下降。
- chunk 太长，虽然 hit@20 高，但引用不可追溯。
- chunk 太短，导致 retrieval 命中很多碎片但答案生成不可用。
- 只在单一 domain 好，其他 domain 明显退化。

### 12.2 Retrieval 决策

可以切换 retrieval 的条件：

- `hybrid_rrf` 的 `span_hit@20` 至少不低于 best single-path baseline。
- `span_mrr` 和 `span_hit@1` 不明显退化。
- per-domain 没有不可接受退化。
- latency 可接受。

不能切换的情况：

- Dense 在平均值上高，但某个 domain 大幅失败且无解释。
- BM25 在特定政策词上更稳，但 hybrid 因截断把 BM25 gold span 挤掉。
- 只看 top-k 结果，不看 per-case details。

### 12.3 Rerank 决策

可以切换 rerank 的条件：

- `span_hit@1` 或 `span_mrr` 稳定提升。
- `span_hit@20` 不下降。
- cross-encoder latency 可接受。
- `cross_encoder_fused` 比 raw cross-encoder 更稳，优先 fused。

不能切换的情况：

- raw cross-encoder 把 gold span 从前面降到后面。
- 分数普遍接近 1.0，但排序指标不提升。
- 只因为个别 case 好看就切默认。

## 13. 冻结与泄漏约束

1. validation gold eval 一旦生成并通过 audit，就冻结。
2. 允许用 train split 构建 dev eval 调参数。
3. 不允许反复调参直到 validation 好看，再声称泛化。
4. 如果某个 gold label 确实有数据错误，必须记录在 `label_fix_audit.json`。
5. gold span eval 只评价 retrieval/rerank，不评价 SFT 模型输出。
6. 如果 SFT 用过 Doc2Dial train，不影响 validation retrieval eval；但 answer-level eval 要继续保持 heldout 边界。

## 14. 推荐实施顺序

1. 新增 Doc2Dial gold eval builder。
2. 新增 all-domain Doc2Dial chunk builder variants。
3. 新增 `configs/domains_doc2dial_gold`，只用于 eval。
4. 跑 chunk gold span coverage audit。
5. 跑 chunking ablation。
6. 选一个候选 chunk variant 作为 retrieval ablation 的固定输入。
7. 跑 BM25 / dense / hybrid RRF 粗召回 ablation。
8. 选一个候选 retrieval variant 作为 rerank ablation 的固定输入。
9. 跑 rerank ablation。
10. 写汇总报告，明确推荐组合、不能推荐的组合、失败 case 类型。

## 15. 第一阶段完成标准

第一阶段完成时，仓库里应该有：

```text
data/eval/doc2dial_gold_retrieval_validation_v1.jsonl
reports/experiments/doc2dial_gold/eval_build_audit.json

data/knowledge/doc2dial_gold/{domain}/chunks_span_atomic_v1.jsonl
data/knowledge/doc2dial_gold/{domain}/chunks_section_small_v1.jsonl
data/knowledge/doc2dial_gold/{domain}/chunks_section_medium_v1.jsonl

configs/domains_doc2dial_gold/{domain}.yaml

reports/experiments/doc2dial_gold/chunk_ablation/comparison.csv
reports/experiments/doc2dial_gold/retrieval_ablation/comparison.csv
reports/experiments/doc2dial_gold/rerank_ablation/comparison.csv
```

并且有一份中文汇总报告：

```text
reports/experiments/doc2dial_gold/doc2dial_gold_retrieval_summary_zh.md
```

报告必须回答：

1. 哪种 chunking 在 gold span eval 上最好。
2. BM25、dense、hybrid RRF 哪个更稳。
3. rerank 有没有真的提高 top1/MRR。
4. ssa / studentaid 和 dmv / va 是否表现不同。
5. 当前项目是否应该切换 `ssa / studentaid` 默认知识库。
6. `irs / medicare` 因为没有 Doc2Dial gold span，暂时不能用同一套结论直接推广。

## 16. 面试可讲版本

可以这样概括：

> 我没有直接凭经验改 chunk 或 reranker，而是先回到 Doc2Dial 的原始标注。这个数据集的每个用户问题都带有 `references.sp_id`，文档里每个 evidence span 有 `id_sp`。所以我先把所有文档按 span 可追踪的方式切成 chunk，并在 chunk 里保留 `span_ids`。这样无论换哪种 chunking、BM25、dense、hybrid RRF 或 cross-encoder rerank，都可以用同一套 gold span 判断：top-k 里有没有真正包含标注证据的 chunk。第一阶段我只比较 chunking、粗召回和 rerank，不混入答案生成和模型微调，避免指标互相污染。

