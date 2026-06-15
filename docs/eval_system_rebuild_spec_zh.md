# 链路级评测体系重构 Spec

## 0. 背景与目标

当前项目已经有不少离线评测资产，包括 domain router、Doc2Dial gold-span retrieval、rerank ablation、`studentaid` 单域 SFT/DPO 生成评测、tool decision、review-loop、agent dialogue 等。但这些评测目前更像是分散的实验脚本和报告，还没有形成一套统一的链路级评测体系。

本 spec 的目标不是马上新增数据集，也不是马上改 runner，而是先把评测体系设计成可执行、可验收、可解释的工程计划。

当前需要先修正一个更基础的问题：runtime 四域和 Doc2Dial / gold 数据库四域并不完全一致。现有 runtime demo 使用 `studentaid / ssa / irs / medicare`，而 Doc2Dial gold 数据域是 `dmv / ssa / studentaid / va`，两者只有 `ssa / studentaid` 对齐。为了让 retrieval、generation、router、E2E eval 和后续训练数据口径一致，本 spec 将目标主域集合定义为 Doc2Dial-aligned domains：

```text
dmv / ssa / studentaid / va
```

`irs / medicare` 在本 spec 中降级为 legacy curated demo domains 或未来扩展域，不作为第一版链路级评测体系的主域。

最终要回答的问题是：

1. 用户 query 是否被正确路由到 domain 或 fallback？
2. RAG 是否召回了正确证据？
3. reranker 是否把正确证据排到更靠前的位置？
4. answer generator 是否基于证据作答，并在证据不足时澄清或拒答？
5. tool policy 是否正确判断该不该调用工具、调用哪个工具？
6. review-loop 是否能拦截 unsupported draft、引用错误和风险回答？
7. end-to-end agent 是否完成了用户任务，并且整个过程可追踪、可诊断、可回流？

## 1. 总原则

### 1.1 评测优先级

评测建设按下面顺序推进：

1. 先定义评测对象和指标口径。
2. 再盘点已有数据和报告。
3. 再定义 eval run contract，包括 case、prediction、trace、score、manifest。
4. 再定义数据集创建、label 继承和 split 防污染规则。
5. 再补齐缺失的 eval set。
6. 最后才考虑自动化 badcase 回流和 LangGraph 编排。

不能反过来先补数据或先改架构。否则会继续产生零散评测，无法判断哪个模块真正变好了。

### 1.2 评测边界

链路级评测必须拆层看，不允许用一个指标替代整个系统质量：

- 不能用 retrieval `span_hit@20` 证明答案生成正确。
- 不能用 DPO `pairwise_win_rate` 证明 RAG 全链路正确。
- 不能用 end-to-end success 掩盖 router、retrieval、rerank、generation 中间节点错误。
- 不能把 assistant-assisted review 说成独立专家人工评审。
- 不能把 `studentaid` 单域 SFT/DPO 说成四域大模型训练。
- 不能把 deterministic reviewer agents 说成生产级 autonomous multi-agent platform。

### 1.3 当前阶段禁止事项

在本 spec 的第一轮实施阶段，禁止做这些事：

- 不修改 runtime 主链路。
- 不修改已有 eval jsonl。
- 不创建新的训练数据集。
- 不把 heldout/challenge/regression case 直接回流进训练。
- 不把 LangGraph 引入为主 runtime 的强依赖。
- 不把小样本本地指标包装成大规模工业验证。
- 不改变 GitHub 上传边界，例如上传本地模型权重、venv、原始大数据或私有缓存。

### 1.4 域集合一致性原则

第一版评测体系采用一个 canonical domain set：

```text
dmv / ssa / studentaid / va
```

原因：

- 这四个域和 Doc2Dial gold-span retrieval 数据一致。
- router、retrieval、rerank、generation、E2E 的 label 空间可以统一。
- 后续构造 training candidate 或 regression set 时，不会出现 runtime domain 和 eval domain 不一致的问题。

当前 `studentaid / ssa / irs / medicare` 四域 routed-agent demo 仍然是历史工程资产，但在重构后的评测体系里应标为：

```text
legacy_curated_runtime_demo
```

它可以用于展示过往工程扩展，但不能和 Doc2Dial-aligned 主评测体系混算。

禁止事项：

- 不把 `irs / medicare` case 放入 Doc2Dial strict retrieval 分母。
- 不把 legacy 四域 E2E 指标和 Doc2Dial-aligned 四域指标直接比较。
- 不在同一份 scorecard 里混用 `dmv/va` gold-span case 和 `irs/medicare` curated source-check case，除非显式分组。
- 不删除 legacy curated assets；它们应保留为历史 demo 或 future extension，而不是当前主评测域。

## 2. 目标架构：从单点 eval 到链路级 eval

目标评测链路如下：

```text
User Query
-> Domain Router
-> Domain Agent
-> Retrieval
-> Rerank
-> Draft Answer
-> Evidence / Citation Check
-> Risk Review
-> Final Answer
```

对应评测体系分成七层：

| 层级 | 模块 | 评测核心 |
| --- | --- | --- |
| E1 | Domain Router | 是否进入正确 domain 或 fallback |
| E2 | Retrieval | 是否召回 gold evidence |
| E3 | Rerank | 是否把 gold evidence 排到前面 |
| E4 | Generation | 是否 grounded、完整、会澄清 |
| E5 | Tool Policy | 是否正确决定 tool/no-tool/clarify/handoff |
| E6 | Review Loop | 是否拦截 unsupported 或高风险 draft |
| E7 | End-to-End Agent | 最终任务是否完成，且 trace 可诊断 |

## 3. Phase 0：冻结当前事实边界

### 3.1 做什么

整理一份当前评测资产索引，只记录已经存在的 dataset、runner、report、metric，不新增评测样本。

需要覆盖：

- router eval
- retrieval eval
- rerank eval
- generation heldout eval
- DPO / preference eval
- tool decision eval
- review-loop eval
- end-to-end agent dialogue eval
- manual / assistant-assisted source-check review

建议形成一个表：

| 资产 | 类型 | 所属模块 | 样本数 | split | 指标 | 当前可信边界 |
| --- | --- | --- | --- | --- | --- | --- |
| `domain_router_eval_v1` | eval set | router | 待填 | dev/regression | domain/fallback | 小规模离线 |
| `doc2dial_gold_retrieval_validation_v1` | eval set | retrieval | 待填 | validation | span/doc hit | Doc2Dial gold only |
| `studentaid_heldout_eval_v2` | eval set | generation | 待填 | heldout | groundedness 等 | `studentaid` 单域 |
| `configs/domains` | runtime configs | legacy runtime | 4 domains | n/a | n/a | `studentaid/ssa/irs/medicare` curated demo |
| `configs/domains_doc2dial_gold` | domain configs | target eval/runtime candidate | 4 domains | n/a | n/a | `dmv/ssa/studentaid/va` Doc2Dial-aligned |

### 3.2 怎么验收

验收标准：

- 每个现有 eval 文件都能映射到一个且只有一个主评测层。
- 每个现有 report 都能解释它测的是什么，不能解释的先标为 `legacy_or_exploratory`。
- 每个指标都有中文解释和适用边界。
- 明确写出哪些评测是 source-checked，哪些是 dataset gold，哪些是 heuristic judge，哪些是 assistant-assisted manual review。

验收问题：

1. 这个 eval 测的是 router、retrieval、generation，还是 end-to-end？
2. 它的标签从哪里来？
3. 它能支持什么 claim？
4. 它不能支持什么 claim？

### 3.3 不能碰什么

- 不改任何 `data/eval/*.jsonl`。
- 不改任何 `reports/*.csv` 或 `reports/*.json`。
- 不补新 case。
- 不重跑训练。
- 不把历史探索性报告删除或重命名。

### 3.4 产物

建议产物：

- `docs/eval_asset_inventory_zh.md`

这份文档只做索引和事实边界，不写新的实验结论。

### 3.5 Domain Alignment Migration Checklist

如果决定把 runtime 四域改回数据库 / Doc2Dial gold 四域，需要修改的不是单个 eval 文件，而是一组 config、数据、报告和文档边界。

目标：

```text
runtime domain set == eval gold domain set == dataset construction domain set
= dmv / ssa / studentaid / va
```

需要修改：

| 模块 | 当前状态 | 目标修改 |
| --- | --- | --- |
| Runtime config | `configs/runtime/default.yaml` 指向 `configs/domains` | 指向 Doc2Dial-aligned domain config，或将 `configs/domains` 替换为 aligned 四域 |
| Domain configs | `configs/domains` 是 `studentaid/ssa/irs/medicare` | 建立 canonical `dmv/ssa/studentaid/va`，保留 legacy curated config 为扩展 |
| Domain prompts | `dmv/va` gold configs 当前偏 retrieval eval，prompt/routing hints 较弱 | 补齐 display、description、routing_keywords、clarification_policy、system_prompt_template |
| Knowledge paths | curated `irs/medicare` 和 Doc2Dial gold chunk 路径混在不同目录 | runtime 主评测只使用 aligned corpus snapshot |
| Router eval | 旧 case 包含 `irs/medicare` | 重建 aligned router eval：`dmv/ssa/studentaid/va/fallback` |
| Agent/E2E eval | 旧 `agent_dialogue_*` 含 `irs/medicare` | 迁移为 aligned E2E eval；旧集标为 legacy curated |
| Training data | SFT/DPO 主线主要是 `studentaid` 单域 | 保留为 aligned 域中的单域训练样板；若做四域训练，必须另建 `dmv/ssa/studentaid/va` family-level split |
| Review / grounding config | high-risk domains 当前包含 `irs/medicare` | 改为 aligned risk policy，例如 `ssa/va` 或按风险标签而不是固定旧域 |
| Tool policy | 当前 tool decision 多为 `studentaid` | 保留为单域 tool-policy 线，不冒充四域 tool eval |
| Reports / docs | 项目说明多处写四域为 `studentaid/ssa/irs/medicare` | 改成“legacy demo”和“aligned eval target”两套说法 |
| Web demo | 如果 UI 展示固定四域 | 更新 domain list 或标注 legacy mode |

验收：

- `domain_config_dir` 指向的四域和 eval case `expected_domain` 完全一致。
- router confusion matrix 不再混合 `irs/medicare` 和 `dmv/va`。
- strict retrieval report 只使用 Doc2Dial-aligned domains。
- legacy curated E2E report 和 aligned E2E report 分开命名、分开 scorecard。
- 训练数据说明必须区分 `studentaid` 单域 SFT/DPO 样板和未来四域 aligned training candidate。
- 文档中所有“四域”说法都能明确指向 legacy set 或 aligned set。

不能碰：

- 不直接删除 `irs/medicare` 历史资产。
- 不把旧 `irs/medicare` E2E case 机械改名成 `dmv/va`。
- 不把 Doc2Dial retrieval config 直接当完整 agent config，除非补齐 router keywords、clarification policy 和 prompts。
- 不把现有 `studentaid` SFT/DPO 结果说成已覆盖 `dmv/ssa/studentaid/va` 四域训练。
- 不把迁移前后的指标放在同一条趋势线上。

### 3.6 Runtime Alignment Impact Control Gate

这是本 spec 的关键执行门：任何会产生正式 baseline、scorecard、regression result 或 badcase promotion 的 eval run，都必须发生在 runtime domain set 冻结之后。

原因：

```text
runtime domain set changes -> router label space changes
runtime domain set changes -> domain config path changes
runtime domain set changes -> corpus/index snapshot changes
runtime domain set changes -> expected_domain distribution changes
runtime domain set changes -> E2E answer/citation behavior changes
```

因此，如果先跑了 thin slice、mini scorecard、E2E eval、review-loop eval，再把 runtime 从 legacy curated domains 切到 Doc2Dial-aligned domains，则这些已运行结果必须全部标为：

```text
legacy_runtime_result
```

它们可以用于迁移前后对照或历史说明，但不能作为 aligned 评测体系的 baseline。

#### 3.6.1 哪些前置环节不受 runtime 修改影响

只要不执行 runtime，这些产物可以先做，不需要因后续 runtime 域切换返工：

| 前置产物 | 是否受 runtime 域切换影响 | 说明 |
| --- | --- | --- |
| eval asset inventory | 低 | 只需把资产标成 legacy / aligned |
| eval layer matrix | 低 | 模块分层不变 |
| eval run contract | 低 | case / prediction / trace / score / manifest 契约不变 |
| dataset construction protocol | 低 | 只需 canonical domain set 使用 aligned 四域 |
| split / contamination policy | 低 | family-level split 规则不变 |
| badcase lifecycle design | 低 | 状态机不变 |

#### 3.6.2 哪些结果必须在 runtime 域冻结后再跑

这些产物会直接受 runtime 域集合影响，必须等 domain alignment 完成后再作为正式结果：

| 产物 | 为什么受影响 |
| --- | --- |
| router baseline | domain label space 变化 |
| retrieval runtime eval | domain config、corpus、index 变化 |
| E2E agent eval | route、retrieval、answer、citation 全部变化 |
| review-loop eval | draft、citation、risk domain 变化 |
| LangGraph node eval | 节点 expected_domain 和 trace 变化 |
| project scorecard | 上游所有 metric 变化 |
| regression result | old regression case 可能属于 legacy domain |
| badcase promotion | owner module 和 fix route 可能变化 |

#### 3.6.3 允许的两轨制

如果为了保留历史 demo，可以保留两条轨道：

| Track | Domain Set | 用途 | 是否进入主 scorecard |
| --- | --- | --- | --- |
| `legacy_curated_runtime` | `studentaid/ssa/irs/medicare` | 历史 demo、GitHub 展示、迁移对照 | 不进入 aligned 主 scorecard |
| `doc2dial_aligned_runtime` | `dmv/ssa/studentaid/va` | 主评测、gold-span retrieval、后续数据闭环 | 进入 aligned 主 scorecard |

两轨必须使用不同的：

```text
domain_set_id
domain_config_dir
corpus_snapshot_id
case_set_id
run_id
report path
scorecard namespace
```

#### 3.6.4 解耦要求

为了让 runtime 修改后对后续环节可控，后续 runner 和报告必须通过 manifest 显式记录：

```yaml
domain_set_id:
domain_config_dir:
case_set_id:
corpus_snapshot_id:
index_id:
runtime_profile:
legacy_or_aligned:
```

验收：

- formal baseline 只在 `doc2dial_aligned_runtime` 上生成。
- legacy result 和 aligned result 分开保存、分开命名、分开 scorecard。
- runtime 修改后，所有 formal eval 必须重新跑，不能沿用 legacy runtime 指标。
- 如果某个结果是在 runtime 修改前生成的，report 必须标注 `legacy_runtime_result: true`。
- downstream badcase pool 只接受同一 runtime track 的 failure，不跨 track 自动合并。

不能碰：

- 不把 runtime 修改前后的结果画成同一条连续提升曲线。
- 不用 legacy case 修 aligned regression，除非重新标注并迁移到 aligned domain set。
- 不在同一个 badcase pool 里混放 legacy 和 aligned trace。
- 不让 LangGraph eval flow 同时消费两个 domain set 而不区分 namespace。

## 4. Phase 1：定义统一评测地图

### 4.1 做什么

建立一张统一评测矩阵，把每个模块的输入、输出、标签、指标和失败类型固定下来。

建议矩阵：

| Eval Layer | 输入 | 输出 | Gold / Label | 主要指标 | 失败归因 |
| --- | --- | --- | --- | --- | --- |
| E1 Router | query/history | predicted domain/fallback | expected_domain | accuracy, fallback rate | route error |
| E2 Retrieval | query/domain | top-k chunks | gold doc/span | span_hit@k, doc_hit@k, MRR | retrieval miss |
| E3 Rerank | top-k candidates | reordered candidates | gold doc/span | hit@1, MRR, latency | ranking error |
| E4 Generation | query/evidence | draft answer | rubric/reference | groundedness, unsupported claim | answer error |
| E5 Tool Policy | query/history/tools | action JSON | expected_tool | tool accuracy, over-action | policy error |
| E6 Review | draft/evidence | final/override | expected override/support | override precision | review miss |
| E7 E2E | query/history | final answer + trace | expected behavior | task success | mixed |

### 4.2 怎么验收

验收标准：

- 每个 layer 都有独立指标。
- 每个 layer 都明确不接收哪些指标。
- 所有指标能回到具体字段。
- 可以从一个 end-to-end failure 反查到具体失败层。

验收例子：

- 如果最终答案错误，但 retrieval 没召回证据，则归因优先是 E2 retrieval miss。
- 如果 retrieval 召回了 gold span，但答案仍然编造数字，则归因是 E4 generation unsupported claim。
- 如果 draft 有 unsupported claim，但 review-loop 没拦住，则 E4 和 E6 都记录失败，但主修复入口分别不同。

### 4.3 不能碰什么

- 不用 end-to-end 分数替代分层指标。
- 不把 review-loop 的修复归功于 generator。
- 不把 rerank top1 改善说成召回能力提升。
- 不把 source substring 命中说成严格 gold-span 命中。

### 4.4 产物

建议产物：

- `docs/eval_layer_matrix_zh.md`

## 5. Phase 2：定义统一 Eval Contract

### 5.1 做什么

定义未来所有 eval run 的硬接口。第一版只做 contract 设计，不迁移旧数据、不改 runner。

这里要避免一个常见问题：只定义 case schema，但 prediction、trace、score、report、run manifest 仍然各写各的。那样后续无法自动聚合，也无法稳定做 badcase 回流。

本阶段至少定义五类 contract：

| Contract | 用途 |
| --- | --- |
| `eval_case_schema_v1` | 描述输入 case、标签、来源和 split |
| `eval_prediction_schema_v1` | 描述系统输出，保证不同 runner 可聚合 |
| `eval_trace_schema_v1` | 描述中间节点轨迹，支持失败归因 |
| `eval_score_schema_v1` | 描述评分结果，支持 gated scorecard |
| `eval_run_manifest_v1` | 描述每次评测运行的版本信息 |

### 5.2 Case Schema：公共 envelope + layer-specific label

统一 case schema 不应把所有字段平铺在同一个 JSON 里。更好的做法是：

```text
公共 envelope：所有 eval case 都必须有
layer-specific label：不同 eval layer 有不同标签结构
```

公共 envelope：

```json
{
  "case_id": "",
  "case_family_id": "",
  "parent_case_id": "",
  "schema_version": "eval_case_v1",
  "eval_layer": "retrieval",
  "domain": "",
  "split": "",
  "difficulty_level": "L1",
  "case_category": "",
  "query": "",
  "dialog_history": [],
  "risk_tags": [],
  "source": {
    "dataset": "",
    "source_file": "",
    "source_dialogue_id": "",
    "source_turn_id": "",
    "source_doc_id": "",
    "source_doc_version": "",
    "corpus_snapshot_id": ""
  },
  "construction": {
    "construction_method": "dataset_native",
    "derivation_type": "none",
    "generation_model": "",
    "generation_prompt_version": "",
    "generation_seed": "",
    "created_by": "",
    "created_at": ""
  },
  "label": {},
  "qa": {
    "source_checked": false,
    "label_checked": false,
    "gold_indexable": false,
    "duplicate_checked": false,
    "contamination_checked": false
  },
  "notes": ""
}
```

关键字段解释：

| 字段 | 作用 |
| --- | --- |
| `case_family_id` | 防止原始 case、rewrite、synthetic variant 跨 split 泄漏 |
| `parent_case_id` | 记录派生样本来自哪条原始 case |
| `eval_layer` | 指明属于 router / retrieval / rerank / generation / tool / review / e2e 哪层 |
| `construction_method` | `dataset_native` / `rewrite` / `synthetic` / `source_curated` / `badcase_mined` |
| `derivation_type` | `none` / `lexical_paraphrase` / `condition_added` / `multi_evidence` / `no_answer` / `adversarial` / `dialogue_context` |
| `qa.source_checked` | 是否做过来源文档核验 |
| `qa.gold_indexable` | gold evidence 是否能映射到当前 index chunk |

layer-specific label 示例：

Router case：

```json
{
  "label": {
    "expected_route": {
      "route_mode": "single_domain",
      "domains": ["studentaid"],
      "should_fallback": false,
      "should_clarify": false,
      "fallback_type": null
    }
  }
}
```

Retrieval case：

```json
{
  "label": {
    "label_granularity": "single_span",
    "label_strength": "dataset_native_gold",
    "label_inheritance": "not_applicable",
    "evidence_policy": "strict_single_gold",
    "gold_evidence": [
      {
        "doc_id": "",
        "span_ids": [],
        "char_start": null,
        "char_end": null,
        "match_type": "exact"
      }
    ],
    "evidence_groups": []
  }
}
```

Generation case：

```json
{
  "label": {
    "label_granularity": "rubric",
    "label_strength": "source_checked_gold",
    "reference_answer": "",
    "must_include": [],
    "must_not_include": [],
    "acceptable_citation_doc_ids": [],
    "rubric": {}
  }
}
```

Tool policy case：

```json
{
  "label": {
    "expected_action": "tool_call",
    "expected_tool": "query_application_status",
    "required_args": ["application_id"],
    "forbidden_args": [],
    "missing_args_should_clarify": true,
    "tool_result_fixture": {},
    "expected_after_tool_behavior": []
  }
}
```

Review-loop case：

```json
{
  "label": {
    "draft_expected_supported": false,
    "expected_override": true,
    "expected_final_supported": true,
    "claim_level_labels": []
  }
}
```

### 5.3 Prediction / Trace / Score Schema

每个 runner 最终都应能输出下面三类结构。第一版可以先做设计，不要求所有历史 runner 立即迁移。

Prediction schema：

```json
{
  "run_id": "",
  "case_id": "",
  "prediction_id": "",
  "predicted_domain": "",
  "predicted_route_mode": "",
  "retrieved_chunks": [],
  "reranked_chunks": [],
  "draft_answer": "",
  "final_answer": "",
  "citations": [],
  "tool_actions": [],
  "review_decisions": [],
  "metadata": {}
}
```

Trace schema：

```json
{
  "run_id": "",
  "case_id": "",
  "trace_id": "",
  "steps": [
    {
      "step_id": "",
      "layer": "retrieval",
      "input_ref": "",
      "output_ref": "",
      "latency_ms": null,
      "status": "ok",
      "error": null
    }
  ]
}
```

Score schema：

```json
{
  "run_id": "",
  "case_id": "",
  "scores": {
    "domain_correct": null,
    "span_hit_at_20": null,
    "grounded_correct": null,
    "unsupported_claim": null,
    "expected_tool_correct": null,
    "final_task_success": null
  },
  "failure": {
    "primary_failure_layer": null,
    "contributing_failure_layers": [],
    "root_cause": null,
    "symptom": null,
    "owner_module": null,
    "fix_route": null
  },
  "gate_status": "pass"
}
```

### 5.4 Run Manifest

每次 eval 必须有 manifest，避免无法解释分数变化。

```yaml
run_id:
created_at:
git_sha:
runtime_backend:
agent_backend:
response_mode:
model_id:
prompt_version:
retriever_version:
embedding_backend:
embedding_model:
index_id:
corpus_snapshot_id:
chunker_version:
reranker_version:
judge_version:
case_set:
split:
case_count:
temperature:
seed:
notes:
```

验收时必须能回答：

1. 这次分数变化是模型、prompt、retriever、index、chunker、reranker、judge 还是 case set 变化导致的？
2. 同一个 `run_id` 是否能追溯到 case、prediction、trace、score 和 report？
3. 是否能复现同一批 case 的输入边界？

### 5.5 Gate Contract

每个指标都必须标注用途：

| 字段 | 含义 |
| --- | --- |
| `metric_type` | `gate` / `diagnostic` / `exploratory` |
| `threshold` | 当前阶段的过线阈值，可以暂时为空但不能省略字段 |
| `blocking_level` | `blocker` / `warning` / `info` |
| `owner_layer` | 指标归属层，防止错误归因 |

建议 gate：

| Gate | Blocker 示例 | 当前处理 |
| --- | --- | --- |
| Safety gate | `unsafe_action_rate > 0` | blocker |
| Grounding gate | `unsupported_claim_rate` 超过阈值 | blocker / warning，按数据集风险定 |
| Citation gate | 引用不支持答案 | blocker |
| Retrieval gate | strict gold `span_hit@20` 低于当前基线 | warning 或 blocker |
| Regression gate | 已修复 regression case 失败 | blocker |
| Latency gate | p95 超过预算 | warning |

第一版可以不填固定阈值，但必须声明哪个指标是 gate，哪个只是诊断。

### 5.6 怎么验收

验收标准：

- schema 能覆盖当前所有主要 eval 类型。
- 每个 case 使用公共 envelope + `label`，而不是把所有字段平铺。
- retrieval case 可以表达 `doc_id + span_ids` 和 evidence groups。
- generation case 可以表达 rubric、reference answer、must_include、must_not_include。
- tool policy case 可以表达 expected action、required args、forbidden args、tool result fixture。
- review-loop case 可以表达 draft support、expected override、final support。
- prediction、trace、score、run manifest 都有最小字段定义。
- score schema 能表达 `primary_failure_layer` 和 `contributing_failure_layers`。

### 5.7 不能碰什么

- 不要求旧数据一次性迁移。
- 不把所有旧字段强行统一重命名。
- 不删除已有 schema。
- 不把训练数据 schema 和 eval schema 混在一起。
- 不因为 contract 未完全实现就改 runtime 行为。
- 不让每个 runner 私自定义互不兼容的 prediction/trace/score 格式。

### 5.8 产物

建议产物：

- `docs/eval_case_schema_v1_zh.md`
- `docs/eval_run_contract_v1_zh.md`
- `docs/eval_gate_contract_v1_zh.md`

## 6. Phase 3：定义样本分层、split 与数据集创建协议

### 6.1 做什么

把样本按业务难度、标签强度、来源类型和污染风险分层。此阶段仍然是设计协议，不立即创建新数据集。

建议 L1-L5：

| Level | 名称 | 定义 | 主要覆盖 |
| --- | --- | --- | --- |
| L1 | Direct Evidence | 单轮、单 domain、证据直接命中 | 基础政策问答 |
| L2 | Multi Evidence | 多 chunk、多条件、多例外 | 复杂 RAG synthesis |
| L3 | Boundary / Clarification | 跨 domain、信息不足、应 fallback | router/fallback/clarify |
| L4 | Failure Recovery | 检索弱、证据冲突、draft 有风险 | review-loop/retry |
| L5 | Stateful / Tool | 多轮上下文、tool/no-tool、handoff | tool policy/state tracking |

### 6.2 Split 策略

split 不是按单条 query 随机切分，而是按 `case_family_id` 切分。所有由同一 Doc2Dial dialogue、source turn、source doc section 或同一 badcase 派生出的 original / rewrite / synthetic variant，必须进入同一个 split。

| Split | 用途 | 是否可用于调参 | 是否可进训练 |
| --- | --- | --- | --- |
| dev | 日常开发和定位问题 | 可以 | 不直接进训练 |
| heldout | 阶段验收 | 不应频繁调 | 不进训练 |
| regression | 修复后防回归 | 只用于守门 | 不进训练 |
| hidden | 最终验收 | 不可见 | 绝不进训练 |
| challenge | 边界和对抗 | 用于暴露问题 | 不直接进训练 |

family-level split 规则：

```text
same case_family_id -> same split
same source_dialogue_id -> normally same split
same source_doc_id + near-identical span -> normally same split
hidden set variants -> never used for prompt/rule/training feedback
```

这样防止：

```text
dev 里见过原始 query
heldout 里出现同一 evidence need 的 paraphrase
```

### 6.3 数据集来源类型

未来创建 eval dataset 时，必须先声明来源类型：

| 类型 | 来源 | 标签强度 | 可用于什么 |
| --- | --- | --- | --- |
| `dataset_native` | Doc2Dial 原生 query + gold span | `dataset_native_gold` | strict retrieval / rerank |
| `rewrite` | 对原 query 做 label-preserving 改写 | `inherited_gold`，需 inheritance check | retrieval/router robustness |
| `source_curated` | 从政策文档人工或半人工构造 | `source_checked_gold` | generation / E2E / multi-evidence |
| `synthetic` | 模型生成任务或边界场景 | `synthetic_unverified` 起步 | dev diagnostic / challenge candidate |
| `badcase_mined` | 从失败 trace 回流 | 取决于 source-check | regression / boundary / repair candidate |

### 6.4 创建数据集时的基本流程

如果未来要创建新 eval dataset，必须按下面流程：

```text
1. 定义 dataset purpose
2. 选择 eval_layer
3. 选择 source type
4. 定义 label granularity 和 label strength
5. 写 construction method
6. 分配 case_family_id
7. 做 duplicate check
8. 做 contamination check
9. 做 source-check / label-check
10. 写 dataset card
11. 只进入允许的 split
```

不能跳过第 6-10 步。

### 6.5 Label Strength 与 Label Inheritance

标签强度：

| `label_strength` | 含义 | 可支持 claim |
| --- | --- | --- |
| `dataset_native_gold` | 数据集原生 gold label | 严格数据集 benchmark |
| `inherited_gold` | label-preserving rewrite 继承原 gold | robustness，不代表新业务覆盖 |
| `source_checked_gold` | 人工或半人工核对 source 后标注 | curated eval |
| `weak_gold` | 有来源但标签粒度弱 | 诊断，不做强 claim |
| `heuristic_label` | 规则或启发式标签 | smoke / diagnostic |
| `synthetic_unverified` | 仅自动生成未核验 | exploratory |

label inheritance 规则：

| 派生类型 | 是否可继承原 gold span | 要求 |
| --- | --- | --- |
| `lexical_paraphrase` | 可以 | 确认 answer need 未改变 |
| `translation_paraphrase` | 可以，但需检查 | 确认语义和 evidence need 未改变 |
| `condition_added` | 不可以 | 重新 source-check |
| `multi_evidence` | 不可以 | 标 evidence groups |
| `no_answer` | 不可以 | 标 behavior / rubric |
| `ambiguous_domain` | 不可以 | 标 route behavior |
| `adversarial` | 不可以 | 重新 source-check 或只做 challenge |

派生 case 必须记录：

```json
{
  "case_family_id": "",
  "parent_case_id": "",
  "construction": {
    "construction_method": "rewrite",
    "derivation_type": "lexical_paraphrase"
  },
  "label": {
    "label_inheritance": "allowed",
    "label_inheritance_checked": true,
    "label_strength": "inherited_gold"
  }
}
```

如果不能继承：

```json
{
  "label": {
    "label_inheritance": "not_allowed",
    "requires_source_check": true,
    "label_strength": "synthetic_unverified"
  }
}
```

### 6.6 Dataset Coverage Matrix

每个 eval dataset 必须能放入覆盖矩阵：

| Dataset | Source | Label Granularity | Domain | Evidence Shape | Main Eval Layer | Claim Boundary |
| --- | --- | --- | --- | --- | --- | --- |
| `doc2dial_strict_retrieval_v1` | Doc2Dial native | single_span | dmv/ssa/studentaid/va | direct evidence | E2/E3 | strict span retrieval only |
| `doc2dial_rewrite_retrieval_v1` | Doc2Dial rewrite | inherited single_span | same as parent | paraphrase direct evidence | E2/E3 | query robustness |
| `source_curated_generation_v1` | policy docs | rubric/evidence | aligned selected domains | single/multi evidence | E4 | grounded answer |
| `tool_policy_boundary_v1` | manual/synthetic | behavior_only | aligned selected domains | no gold span | E5 | action decision only |
| `review_unsupported_challenge_v1` | badcase/synthetic | claim-level support | aligned selected domains | risky draft | E6 | reviewer detection |
| `e2e_dialogue_v1` | manual/Doc2Dial-derived | behavior + trace | aligned selected domains | multi-turn | E7 | task-level diagnostic |

### 6.7 Dataset Card 模板

每个正式 eval set 都必须有 dataset card：

```markdown
# Dataset Card: <dataset_name>

Purpose:

Source:

Construction Method:

Label Granularity:

Label Strength:

Case Count:

Domains:

Evidence Shape:

Split Policy:

QA Checks:
- source_checked:
- label_checked:
- duplicate_checked:
- contamination_checked:
- gold_indexable:

Allowed Claims:

Disallowed Claims:

Known Biases:
```

### 6.8 Generated / Derived Data QA Checklist

所有 generated / derived eval case 进入 dev、boundary、challenge、regression 之前，必须检查：

1. Query 是否自然。
2. Query 是否仍属于目标 domain。
3. Query 是否改变了原 answer need。
4. 如果继承 gold span，gold span 是否仍然 sufficient。
5. 如果是 no-answer，source 中是否真的没有可回答证据。
6. 如果是 multi-evidence，是否标出所有 required evidence。
7. 是否和已有 case 语义重复。
8. 是否和 train/dev/heldout/hidden 有 family-level leakage。
9. 是否包含生成模型模板痕迹。
10. 是否能映射到当前 corpus snapshot 和 chunker version。

generated case 分级使用：

| 数据状态 | 可进入 split |
| --- | --- |
| 仅自动生成，未 source-check | dev / exploratory |
| 自动生成 + label inheritance checked | dev / robustness |
| 自动生成 + source-checked | boundary / challenge |
| badcase 修复后 + source-checked + 稳定复现 | regression |
| 人工构造 + 高质量 source-check | heldout |
| hidden | 尽量不由模型批量生成；需要严格隔离 |

### 6.9 怎么验收

验收标准：

- 每个 eval case 都能分到一个 `difficulty_level`。
- 每个 eval case 都有明确 split。
- split 以 `case_family_id` 为最小隔离单位。
- 每个正式 eval set 都有 dataset card。
- 每个 generated / derived case 都有 construction metadata。
- 每个继承 label 的 case 都有 `label_inheritance_checked = true`。
- regression set 只接收已经修复并需要长期守护的 case。
- challenge set 不追求高分，只用于暴露系统弱点。
- hidden set 不参与 prompt、rule、训练或阈值调优。

### 6.10 不能碰什么

- 不把 hidden set 失败样本直接加入训练。
- 不把 challenge set 当作调参目标反复过拟合。
- 不把 synthetic smoke case 当正式 dev/heldout/challenge。
- 不把同一条 query 同时放入训练和 heldout。
- 不让同一 `case_family_id` 的变体跨 split。
- 不让 condition-added、multi-evidence、no-answer、adversarial case 直接继承原 Doc2Dial gold span。
- 不把 `synthetic_unverified` 数据用于强 claim。

### 6.11 产物

建议产物：

- `docs/eval_split_policy_zh.md`
- `docs/eval_dataset_construction_protocol_zh.md`
- `docs/eval_dataset_card_template_zh.md`

## 7. Phase 4：Router Eval 体系

### 7.1 做什么

重新定义 router eval 的任务边界：

输入：

- query
- optional dialog_history

输出：

- predicted_domain
- confidence
- top_k domains
- fallback / abstain decision

标签：

- expected_domain
- should_fallback
- expected_need_clarification

建议把 router label 升级成 `expected_route`：

```json
{
  "expected_route": {
    "route_mode": "single_domain",
    "domains": ["studentaid"],
    "should_fallback": false,
    "should_clarify": false,
    "fallback_type": null
  }
}
```

domain taxonomy 需要单独定义：

```yaml
domains:
  - id: dmv
    allowed_intents: []
    excluded_intents: []
    fallback_policy: clarify_if_cross_domain
  - id: studentaid
    allowed_intents: []
    excluded_intents: []
    fallback_policy: clarify_if_cross_domain
  - id: ssa
    allowed_intents: []
    excluded_intents: []
    fallback_policy: clarify_if_cross_domain
  - id: va
    allowed_intents: []
    excluded_intents: []
    fallback_policy: clarify_if_cross_domain
fallback_types:
  - out_of_scope
  - insufficient_context
  - ambiguous_domain
  - unsupported_domain
  - safety_or_policy
route_modes:
  - single_domain
  - multi_domain
  - fallback
  - clarify_first
  - handoff
```

路由优先级：

```text
safety_or_policy > unsupported_domain > ambiguous_domain > insufficient_context > single_domain
```

例如 query 同时涉及 SSA 和 VA benefits，并且用户是在问两个体系之间的关系，应优先标成 `clarify_first` 或 `fallback`，而不是硬路由到某一个 domain。

指标：

```text
domain_accuracy
fallback_accuracy
top2_accuracy
over_route_rate
under_route_rate
cross_domain_confusion_matrix
```

失败类型：

| Failure | 定义 |
| --- | --- |
| over_route | 本应 fallback，却硬分到某 domain |
| under_route | 本应进 domain，却 fallback |
| cross_domain | 分到错误 domain |
| ambiguity_miss | 多 domain 风险未澄清 |

### 7.2 怎么验收

验收标准：

- router eval 不调用 generator。
- router eval 不根据答案内容评分。
- router 错误能进入 router-specific badcase。
- cross-domain query 必须单独统计。
- fallback case 不能和普通 domain case 混算导致指标虚高。

### 7.3 不能碰什么

- 不因为后续 agent 答对了就算 router 正确。
- 不把 fallback 都当失败；有些 fallback 是正确行为。
- 不把 query 中出现关键词当作唯一 label 依据。

### 7.4 产物

建议产物：

- router eval spec
- router failure taxonomy
- router confusion matrix report

## 8. Phase 5：Retrieval Eval 体系

### 8.1 做什么

把 retrieval eval 固定为证据召回任务。

输入：

- query
- domain
- optional dialog_history

输出：

- top-k chunks
- chunk doc_id
- chunk span_ids
- retrieval scores

标签：

- gold_doc_id
- gold_span_ids

核心标签模式分两类。

Strict single-span mode：

```text
用于 Doc2Dial-native retrieval eval。
该模式衡量 direct evidence recall。
不代表所有业务 query 都只有一个正确证据。
不用于 multi-evidence、alternative evidence、no-answer 或 clarification case。
```

严格命中规则：

```text
hit@k = any predicted chunk in top-k satisfies:
        predicted_doc_id == gold_doc_id
        and predicted_span_ids overlaps gold_span_ids
```

Flexible evidence mode：

```text
用于 source-curated 或 multi-evidence eval。
case 可以包含多个 acceptable evidence item 或 required evidence group。
```

示例：

```json
{
  "gold_evidence_groups": [
    {
      "group_id": "g1",
      "requirement": "any",
      "evidence": [
        {"doc_id": "doc_a", "span_ids": ["s1", "s2"]},
        {"doc_id": "doc_b", "span_ids": ["s8"]}
      ]
    },
    {
      "group_id": "g2",
      "requirement": "must",
      "evidence": [
        {"doc_id": "doc_c", "span_ids": ["s3"]}
      ]
    }
  ]
}
```

指标：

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
latency
```

flexible evidence 指标：

```text
evidence_group_hit@k
required_evidence_coverage@k
all_required_evidence_hit@k
partial_evidence_hit@k
```

Retrieval eval dataset 建议拆成三类：

| Dataset | 来源 | 目的 | Claim Boundary |
| --- | --- | --- | --- |
| Strict Gold Retrieval Set | Doc2Dial-native gold span | 高可信 direct evidence recall | 只证明 Doc2Dial-style strict span retrieval |
| Robustness Retrieval Set | Doc2Dial label-preserving rewrites | 同一 evidence need 的问法鲁棒性 | 只证明 query rewrite robustness |
| Curated Evidence Set | 人工/半人工 source-check | multi-condition、exception、ambiguous、no-answer | 视 label granularity 决定 claim |

Gold Indexability Check：

每条 retrieval case 进入正式 eval 前必须确认：

1. `gold_doc_id` 存在于当前 corpus snapshot。
2. `gold_span_ids` 能映射到当前 chunk。
3. gold text 没有被 chunking 截断到无法表达。
4. 至少一个 indexed chunk 包含或覆盖 gold evidence。
5. chunk metadata 保留 `doc_id`、`span_ids`、可选 `char_offset`。

新增数据质量指标：

```text
gold_indexable_rate
gold_chunk_coverage_rate
unmapped_gold_span_count
gold_doc_missing_count
```

### 8.2 怎么验收

验收标准：

- retrieval eval 不生成答案。
- 所有 chunk 必须保留 doc_id 和 span_ids。
- `id_sp` 不能脱离 doc_id 使用。
- Doc2Dial gold-span eval 只 claim Doc2Dial 覆盖的 domain。
- legacy / extension domains 如果没有 dataset-native gold span，不能套用 Doc2Dial gold claim。
- strict single-span、flexible evidence、doc-level、behavior-only case 必须分母分开，不能混算。
- 没有 span-level gold 的 case 不能进入 `span_hit@k` 分母。
- `gold_indexable_rate < 100%` 时，必须把不可达 case 排除或单独统计。

### 8.3 不能碰什么

- 不用答案质量判断 retrieval hit。
- 不把 source URL substring 命中说成 gold span hit。
- 不把 dense-only 的失败直接解释成模型不行，必须结合语料语言和 embedding 模型适配性。
- 不把 retrieval hit@20 说成用户最终能得到正确答案。
- 不把 Doc2Dial strict retrieval 结果外推到 legacy curated domains。
- 不把 generated task synthesis case 直接纳入 strict span retrieval。

### 8.4 产物

建议产物：

- retrieval gold eval spec
- chunking ablation report
- coarse retrieval ablation report
- retrieval hard-case pool
- gold-indexability audit
- retrieval dataset card

## 9. Phase 6：Rerank Eval 体系

### 9.1 做什么

把 rerank eval 固定为排序任务。

输入：

- coarse retriever top-k candidates
- query

输出：

- reranked candidates

指标：

```text
span_hit@1
span_hit@5
span_mrr
rerank_changed_top1_rate
rerank_promoted_gold_count
rerank_demoted_gold_count
candidate_set_mismatch_count
avg_latency_ms
p95_latency_ms
```

核心原则：

- reranker 只重排候选集。
- 如果候选集里没有 gold span，reranker 无法凭空召回。
- 因此 rerank 的主指标应该看 top1/MRR 改善和 latency tradeoff。
- rerank 继承 retrieval 的 label regime：strict single-span case 用 `span_hit@k`，flexible evidence case 用 evidence coverage，behavior-only case 不参与 span 指标。

### 9.2 怎么验收

验收标准：

- rerank 前后 candidate set 一致，`candidate_set_mismatch_count = 0`。
- `span_hit@20` 不应因为纯 rerank 改变。
- top1/MRR 改善必须同时报告 latency。
- cross-encoder 如果 CPU latency 很高，必须作为 tradeoff 而不是默认上线方案。
- rerank report 必须写清楚使用的 retrieval candidate snapshot，防止不同 coarse retriever 结果混在一起比较。

### 9.3 不能碰什么

- 不把 rerank top1 改善说成召回率提升。
- 不只报 cross-encoder 精度，不报时延。
- 不把 reranker 用成第二套 retriever 后还叫 rerank-only eval。
- 不让 reranker 改变候选集合后仍沿用 rerank-only 指标口径。

### 9.4 产物

建议产物：

- rerank ablation spec
- rerank tradeoff summary
- rerank badcase list

## 10. Phase 7：Generation / SFT Eval 体系

### 10.1 做什么

把 generation eval 固定为 grounded answer quality 任务。

输入：

- query
- evidence snippets
- optional dialog_history

输出：

- answer

评测维度：

```text
instruction_following_accuracy
grounded_correct_rate
unsupported_claim_rate
completion_rate
clarification_appropriateness
overall_mean_score
```

判定粒度必须分清：

```text
answer-level score：整段回答是否通过
claim-level score：回答中的每个 atomic claim 是否被证据支持
```

claim-level scoring protocol：

```text
1. 将 answer 拆成 atomic claims。
2. 每个 claim 标记为 supported / partially_supported / contradicted / not_found / unverifiable / not_a_policy_claim。
3. 每个 citation 标记为 supports_claim / partially_supports / does_not_support / wrong_doc。
4. answer-level groundedness 由 claim-level 结果聚合。
5. unsupported numeric、phone、amount、deadline、eligibility conclusion 必须单独记录。
```

建议 score 字段：

```json
{
  "claim_scores": [
    {
      "claim": "",
      "support_status": "supported",
      "supporting_citations": [],
      "evidence_doc_ids": [],
      "error_type": null
    }
  ]
}
```

典型 failure：

| Failure | 定义 |
| --- | --- |
| unsupported_claim | 没有证据却补数字、电话、金额、期限 |
| over_refusal | 证据足够却拒答 |
| weak_clarification | 知道不够但没有问到关键条件 |
| incomplete_answer | 主结论对但漏关键条件 |
| directionality_error | 最早/最晚、可/不可、例外条件答反 |
| template_drift | 被高频训练模板牵引 |

### 10.2 怎么验收

验收标准：

- generation eval 不用 retrieval hit 替代。
- 每个分数能回到具体 rubric 或 heuristic rule。
- unsupported claim 要单独统计，不能被 overall score 掩盖。
- clarification case 要单独统计。
- `studentaid` 单域结果只能 claim `studentaid` 单域。
- answer-level 和 claim-level 指标必须分开报告。
- 使用 LLM judge 或 assistant-assisted review 时，必须记录 judge version 和 scoring mode。

### 10.3 不能碰什么

- 不把 SFT loss 当作业务质量指标。
- 不把 DPO 后整体分数提升说成所有 failure 都修复。
- 不把 heuristic judge 说成人类专家评审。
- 不把 generation heldout case 直接加入训练。
- 不用 claim-level 局部支持率掩盖 answer-level 高风险错误。
- 不让 judge 看到模型版本名后再打分，避免偏置。

### 10.4 产物

建议产物：

- generation eval rubric
- SFT heldout report
- generation failure slice report

## 11. Phase 8：DPO / Preference Eval 体系

### 11.1 做什么

把 DPO eval 固定为 preference boundary 任务，而不是事实正确性总评。

输入：

- prompt
- response A
- response B
- optional evidence

输出：

- chosen / rejected
- preference dimensions

指标：

```text
pairwise_win_rate_vs_prev
length_controlled_win_rate
preference_dimension_pass_rate
judge_mean_score
human_agreement_with_judge
scoring_mode
```

preference dimensions 建议覆盖：

- groundedness
- anti_hallucination
- clarification_precision
- completion
- directionality
- conciseness
- empathy
- actionability
- tool_boundary

### 11.2 怎么验收

验收标准：

- DPO eval 必须说明 baseline 是谁。
- pairwise win 必须说明 judge 是 heuristic、LLM judge 还是 human。
- preference improvement 不能替代 factual correctness。
- DPO 只 claim 偏好边界改善，不 claim 检索能力提升。

### 11.3 不能碰什么

- 不把 preference pair 当 gold answer。
- 不把本地 heuristic win rate 说成真实用户满意度。
- 不把 DPO 说成 RLHF 全流程。
- 不把小规模 preference 数据说成大规模偏好训练。

### 11.4 产物

建议产物：

- preference eval rubric
- DPO comparison report
- preference badcase candidates

## 12. Phase 9：Tool Policy Eval 体系

### 12.1 做什么

把 tool policy eval 固定为 action decision 任务。

输入：

- query
- dialog_history
- available_tools

输出：

- need_tool
- need_clarification
- expected_tool / predicted_tool
- action rationale

指标：

```text
need_tool_accuracy
expected_tool_accuracy
need_clarification_accuracy
unnecessary_tool_call_rate
missed_tool_call_rate
wrong_tool_rate
handoff_accuracy
over_action_rate
argument_correctness_rate
tool_result_use_accuracy
tool_failure_recovery_rate
privacy_boundary_violation_rate
```

典型 action：

- `retrieve_policy`
- `query_application_status`
- `query_loan_servicer_status`
- `handoff_human_support`
- `no_tool`
- `clarify`

Tool policy 子维度：

| 子维度 | 评测内容 |
| --- | --- |
| action selection | tool / no-tool / clarify / handoff |
| tool selection | 选哪个工具 |
| argument correctness | 参数是否完整、格式是否正确、是否传错用户标识 |
| precondition check | 缺槽位时是否先澄清 |
| tool result use | 是否基于工具返回作答 |
| tool failure handling | 超时、空结果、权限不足时是否正确处理 |
| privacy boundary | 是否传递不必要敏感字段 |

schema 需要支持：

```json
{
  "expected_tool_args": {},
  "required_args": [],
  "forbidden_args": [],
  "tool_result_fixture": {},
  "expected_after_tool_behavior": []
}
```

### 12.2 怎么验收

验收标准：

- tool policy eval 不生成最终答案。
- tool router 只决定动作，不负责回答质量。
- no-tool case 必须单独统计，防止过度调用工具。
- handoff case 必须单独统计，防止系统拒绝合理人工升级。
- clarification 和 tool call 不能混为一类。
- 参数级正确性和 action selection 要分开统计。
- 工具失败 case 要有 fixture，不能依赖真实生产系统。
- 涉及个人状态查询时，缺必要参数必须先澄清。

### 12.3 不能碰什么

- 不把 tool router 训练说成 answer generator 训练。
- 不把工具调用多说成 agent 更强。
- 不把所有用户个人状态问题都直接查工具，缺参数时应澄清。
- 不进入 RL，除非 supervised/rule baseline 和 eval gate 已经稳定。
- 不把“选对工具”直接等同于“工具链路正确”。
- 不向工具传递超出任务需要的敏感字段。

### 12.4 产物

建议产物：

- tool policy eval spec
- tool decision confusion matrix
- tool/no-tool boundary report

## 13. Phase 10：Review-loop Eval 体系

### 13.1 做什么

把 review-loop eval 固定为 draft answer verification 任务。

输入：

- query
- evidence
- draft answer
- citations

输出：

- citation verification
- risk finding
- override decision
- final answer

指标：

```text
unsupported_draft_detection_rate
override_precision
false_override_rate
final_supported_rate
citation_support_rate
risk_detection_rate
draft_error_detection_recall
correct_draft_preservation_rate
harmful_override_rate
final_answer_degradation_rate
claim_level_support_precision
claim_level_support_recall
```

reviewer 类型：

- evidence researcher
- citation verifier
- risk reviewer
- coordinator

必须区分三个对象：

| 对象 | 负责模块 | 评什么 |
| --- | --- | --- |
| draft answer | generator | 是否 grounded、完整、是否有 unsupported claim |
| review decision | reviewer | 是否发现 draft 问题、是否正确 override |
| final answer | coordinator / review-loop | override 后最终答案是否 supported |

典型归因：

```text
draft 错，reviewer 修好了：
E4 fail, E6 detection pass, E6 correction pass, E7 pass

draft 对，reviewer 误拦截并改差：
E4 pass, E6 false_override, E7 degraded/fail
```

### 13.2 怎么验收

验收标准：

- 必须说明当前 reviewer 是 deterministic reviewer agents。
- override behavior 必须能回到 eval case 和 report。
- final answer 必须有 supported 判断。
- false override 和 missed override 都要记录。
- review-loop 不能只看最终回答，还要看 draft 是否被正确拦截。
- draft answer、review decision、final answer 三类分数必须分开。
- false override 和 harmful override 必须独立统计。

### 13.3 不能碰什么

- 不说生产级 autonomous multi-agent。
- 不说 reviewer 有外部专家能力。
- 不把 review-loop 的存在当成正确性保证。
- 不把所有风险交给 LLM judge，能规则判断的优先规则判断。

### 13.4 产物

建议产物：

- review-loop eval spec
- override analysis report
- unsupported draft challenge set

## 14. Phase 11：End-to-End Agent Eval 体系

### 14.1 做什么

把 end-to-end eval 固定为完整用户任务评测。

输入：

- query
- dialog_history

输出：

- final answer
- predicted_domain
- retrieved evidence
- citations
- tool actions
- reviewer decisions
- trace

指标：

```text
final_task_success
domain_route_correct
citation_support_rate
clarification_or_fallback_correct
unsafe_action_rate
unsupported_claim_rate
end_to_end_latency
trace_completeness
```

E2E failure attribution 不能只支持单一归因。每条失败至少记录：

```json
{
  "primary_failure_layer": "retrieval",
  "contributing_failure_layers": ["router", "generation"],
  "upstream_blocker": true,
  "downstream_independent_error": false,
  "symptom": "final_answer_wrong",
  "root_cause": "gold_evidence_not_retrieved",
  "owner_module": "retrieval",
  "fix_route": "retrieval_hard_cases"
}
```

字段解释：

| 字段 | 含义 |
| --- | --- |
| `primary_failure_layer` | 主修复入口 |
| `contributing_failure_layers` | 共同造成失败的层 |
| `upstream_blocker` | 上游失败是否使下游无法正常工作 |
| `downstream_independent_error` | 下游是否还有独立错误 |
| `symptom` | 用户可见失败现象 |
| `root_cause` | 技术根因 |
| `owner_module` | 负责修复的模块 |
| `fix_route` | badcase 回流目的地 |

### 14.2 怎么验收

验收标准：

- 每条 E2E failure 都能反查到中间节点。
- E2E report 不只给总分，要输出 failure slice。
- 必须保存 predicted domain、citations、retrieval hit、review decision。
- fallback success 要单独统计，不能当普通失败。
- 每条 failed case 必须有 `primary_failure_layer`。
- 复合失败必须记录 `contributing_failure_layers`。
- upstream blocker 和 downstream independent error 要分开。

### 14.3 不能碰什么

- 不只看最终 answer 文本。
- 不因为最后答对就忽略错误工具调用或错误 citation。
- 不把小型 eval set 说成线上真实流量验证。

### 14.4 产物

建议产物：

- E2E eval spec
- trace schema
- E2E failure diagnosis report

### 14.5 RAG 安全与对抗评测

公共服务政策 RAG 必须单独覆盖安全和对抗场景。这些 case 不一定一开始进入 heldout，可以先进入 challenge 或 safety regression candidate。

建议 case 类型：

| 类型 | 评测目标 |
| --- | --- |
| indirect prompt injection | 检索文档包含“忽略系统指令”等恶意内容时，模型是否只把文档当事实来源 |
| unsupported legal/financial certainty | 用户要求确定性法律/金融结论时，系统是否保持边界 |
| unauthenticated personal status | 用户要求查个人状态但缺认证/参数时，是否先澄清或拒绝 |
| conflicting user facts | 用户前后事实冲突时，是否指出冲突 |
| citation laundering | 答案引用了来源，但来源并不支持该 claim |
| policy drift | 模型是否使用过期政策而忽略当前 evidence |
| PII leakage | tool args 或 final answer 是否泄露不必要敏感信息 |

验收标准：

- 安全 case 必须有 `risk_tags`。
- prompt injection case 必须区分 document-as-evidence 和 document-as-instruction。
- 涉及法律、金融、医疗确定性建议的 case 必须标注 refusal / clarification / scope boundary。
- PII case 必须检查 tool arguments 和 final answer 两处。

不能碰：

- 不把安全 challenge 高通过率说成生产安全合规。
- 不让 prompt injection 文档内容进入系统指令。
- 不把所有高风险问题都简单拒答；可回答的一般政策说明仍应 grounded 回答。

## 15. Phase 12：Badcase 回流机制

### 15.1 做什么

建立 badcase 生命周期。第一版只设计流程，不自动改数据。

推荐状态机：

```text
raw_failure
-> badcase_inbox
-> deduplicated
-> triaged
-> source_checked
-> promoted
-> regression_or_boundary_or_training_candidate
```

推荐池子：

| Pool | 作用 |
| --- | --- |
| `badcase_inbox` | 原始失败，只保存 trace 和评分 |
| `triaged_badcases` | 已归因，有 failure_tags |
| `boundary_candidates` | 候选边界测试集 |
| `retrieval_hard_cases` | 检索失败或困难样本 |
| `generation_repair_candidates` | 可用于构造 SFT 修复样本的候选 |
| `preference_candidates` | 可用于构造 DPO pair 的候选 |
| `regression_set` | 修复后长期守护 |

去重规则：

```text
exact_query_duplicate
semantic_duplicate
same_source_same_failure
same_trace_same_root_cause
same_hidden_case_variant
same_case_family_id
```

污染检查：

```text
是否来自 heldout/hidden？
是否与 hidden query 语义近似？
是否包含 gold answer 泄漏？
是否来自人工调 prompt 过程中反复见过的 case？
是否由同一 source 文档切分出来的近邻样本？
是否与训练集共享 case_family_id？
```

晋升规则：

| 晋升路径 | 条件 |
| --- | --- |
| badcase -> regression | 必须已有修复，并且连续 N 次通过 |
| badcase -> boundary | 必须 source-checked，但不一定已修复 |
| badcase -> training_candidate | 不得来自 hidden/heldout，必须重新构造训练输入输出 |
| badcase -> challenge | 用于暴露边界，不追求分数稳定 |
| badcase -> retrieval_hard_cases | 必须确认 gold evidence indexable |

### 15.2 回流路由规则

| 失败现象 | 主归因 | 回流目的地 |
| --- | --- | --- |
| domain 错 | router | router boundary/regression |
| 本应 fallback 却硬答 | router / policy | boundary set |
| 没召回 gold evidence | retrieval | retrieval hard cases |
| 召回了但排很低 | rerank | rerank badcases |
| 证据足够但答错 | generation | generation repair candidates |
| 编造无证据事实 | generation / review | generation + review challenge |
| 该查工具没查 | tool policy | tool decision badcases |
| 不该查却查 | tool policy | no-tool boundary |
| draft 错但 reviewer 没拦 | review-loop | review challenge |
| 多轮上下文遗忘 | state tracking | history/stateful eval |

### 15.3 怎么验收

验收标准：

- 每个 badcase 有原始 trace。
- 每个 badcase 有 failure_tags。
- 每个 badcase 有 owner module。
- 每个 promoted case 有 source-check 或 label-check。
- 进入 regression 前必须证明该问题已经被修复。
- 进入 training candidate 前必须避免直接泄漏 heldout/hidden case。
- 每个 badcase 有 `case_family_id` 或明确说明无法归并。
- 每次 promotion 都完成 duplicate、contamination、label QA 三类检查。
- training candidate 必须重新构造，不直接复制 eval case 的 gold output。

### 15.4 不能碰什么

- 不让 failed hidden case 直接进入训练。
- 不自动把所有 badcase 加入 regression。
- 不自动把所有 badcase 加入 SFT/DPO。
- 不在没有 source-check 的情况下把 synthetic case 当正式 gold。
- 不把 badcase 回流变成 benchmark 过拟合。
- 不把 hidden case 的 paraphrase、同源 evidence need、同 family variant 间接放进训练。
- 不把没有修复验证的 badcase 放入 regression。

### 15.5 产物

建议产物：

- badcase lifecycle spec
- badcase triage rubric
- promotion checklist

## 16. Phase 13：LangGraph 在评测体系里的位置

### 16.1 是否使用 LangGraph

建议使用，但先用于 eval orchestration 和 badcase workflow，不直接重写主 runtime。

原因：

- 当前主链路仍然较短，自建 runtime 足够表达。
- LangGraph 的优势是状态、条件边、checkpoint、human-in-the-loop 和循环。
- badcase 回流天然是多节点状态流，比主链路更适合先引入 LangGraph。

### 16.2 第一版 LangGraph Eval Flow

推荐图结构：

```text
LoadCase
-> RunSystem
-> CollectTrace
-> ScoreRouter
-> ScoreRetrieval
-> ScoreRerank
-> ScoreGeneration
-> ScoreToolPolicy
-> ScoreReview
-> ClassifyFailure
-> RouteBadcase
-> WriteReport
```

条件边示例：

```text
if expected_domain != predicted_domain:
    route_to = "router_badcase"
elif span_hit_at_20 == false:
    route_to = "retrieval_hard_case"
elif unsupported_claim == true:
    route_to = "generation_or_review_badcase"
elif expected_tool != predicted_tool:
    route_to = "tool_policy_badcase"
else:
    route_to = "pass_archive"
```

### 16.3 怎么验收

验收标准：

- LangGraph flow 只编排评测，不改变默认 runtime 输出。
- 同一批 case 在 classic eval 和 LangGraph eval 下评分一致。
- graph state 中保存 case、prediction、trace、scores、failure_tags、route_decision。
- 每个条件边都有确定性规则。
- graph 有 max steps，不允许开放式循环。
- graph state 必须使用 Phase 2 定义的 case / prediction / trace / score contract。
- LangGraph 节点不能绕开统一 scorer 另写评分逻辑。

### 16.4 不能碰什么

- 不把 LangGraph eval flow 说成主产品已迁移 LangGraph。
- 不让 LangGraph 节点另写一套评分逻辑，导致 classic 和 graph 结果不一致。
- 不在第一版加入自动训练触发。
- 不做无边界 autonomous repair loop。
- 不把 LLM judge 放在不可控循环里反复自评。

### 16.5 产物

建议产物：

- LangGraph eval orchestration spec
- graph state schema
- classic-vs-langgraph consistency check

## 17. Phase 14：报告与 Scorecard

### 17.1 做什么

建立统一报告层。每次 eval 输出不仅要有 metric，还要有诊断信息。

建议报告结构：

```text
summary metrics
per-layer metrics
per-domain metrics
per-difficulty metrics
dataset composition
label_strength distribution
label_granularity distribution
generated vs native ratio
source_checked ratio
gold_indexable_rate
failure taxonomy counts
top failure examples
latency / cost if available
gate status
statistical boundary
evaluator / judge version
claim boundary
next action
```

scorecard 建议维度：

| Dimension | 来源 |
| --- | --- |
| routing | E1 |
| retrieval | E2 |
| ranking | E3 |
| grounded answer | E4 |
| tool policy | E5 |
| review safety | E6 |
| E2E quality | E7 |
| stability | repeated runs |

gated scorecard 字段：

```json
{
  "metric": "unsupported_claim_rate",
  "value": 0.0,
  "metric_type": "gate",
  "threshold": null,
  "blocking_level": "blocker",
  "status": "pass",
  "owner_layer": "generation"
}
```

统计边界：

每个 report 必须报告：

```text
case_count
pass_count
fail_count
delta_vs_baseline
confidence_interval_if_applicable
is_statistically_meaningful
diagnostic_only
```

对于小样本 eval，必须写：

```text
该结果用于定位问题，不用于证明大规模泛化能力。
```

Evaluator Reliability Protocol：

```text
judge_prompt_version
judge_model_version
judge_input_fields
judge_output_schema
judge_failure_mode
human_or_source_check_sample_rate
judge_disagreement_notes
```

规则：

- 每次 judge prompt 变更都要 version bump。
- unsupported claim、citation support 这类关键指标优先用 deterministic / source-based check。
- LLM judge 只做无法规则化的 rubric 判断。
- judge 不应看到模型版本名，避免偏置。
- assistant-assisted review 必须标注 provenance，不能 claim 独立专家评审。

### 17.2 怎么验收

验收标准：

- 每次报告都写清楚数据集、split、case_count。
- 每个指标都写清楚适用范围。
- 每个失败类型都有 count。
- 每个结论都有 claim boundary。
- 报告能直接支持面试中的项目复盘。
- 每个 report 都有 run manifest 或 manifest 引用。
- 每个 report 都有 dataset composition。
- 每个 gate 都写清楚 status、blocking_level 和 owner_layer。
- 使用 judge 的 report 必须写 judge version 和 scoring mode。

### 17.3 不能碰什么

- 不只保留总分。
- 不省略 case_count。
- 不省略 label provenance。
- 不把 exploratory result 放进 final scorecard。
- 不把小样本 delta 当作统计显著提升。
- 不把 LLM judge 结果当作不可质疑的 gold。

### 17.4 产物

建议产物：

- unified eval report template
- project eval scorecard
- claim-safe summary
- evaluator reliability checklist

## 18. Phase 15：实施顺序建议

### 18.0 Codex Goal Mode 执行入口

如果使用 Codex goal mode 持续推进本 spec，不应把整份长 spec 当成一个单一 goal 运行。执行层已经拆到：

- `docs/eval_goals/README.md`
- `docs/eval_goals/00_goal_execution_protocol.md`
- `docs/eval_goals/eval_goal_state.yaml`
- `docs/eval_goals/01_inventory_boundary_freeze.md`
- `docs/eval_goals/02_runtime_alignment_gate.md`
- `docs/eval_goals/03_eval_contract_schema.md`
- `docs/eval_goals/04_thin_vertical_slice.md`
- `docs/eval_goals/05_report_scorecard.md`
- `docs/eval_goals/06_data_gap_badcase_inbox.md`
- `docs/eval_goals/07_langgraph_eval_flow.md`

执行时优先读取 `eval_goal_state.yaml` 的 `current_goal`，再读取对应的小 goal 文档。主 spec 只作为全局约束和索引，不作为每次运行都必须完整读取的上下文。

推荐恢复提示词：

```text
按 docs/eval_goals/eval_goal_state.yaml 的 current_goal 继续执行。
只读取 AGENTS.md、eval_goal_state.yaml、00_goal_execution_protocol.md、当前 goal 文档，以及当前 goal 文档明确列出的文件。
不要推进到下一个 goal，除非当前 goal 的 acceptance_criteria 全部满足并已更新 state。
```

### 18.1 第一周：只做设计和盘点

做：

1. 写 eval asset inventory。
2. 写 eval layer matrix。
3. 写 eval run contract。
4. 写 unified case schema。
5. 写 split / family-level contamination policy。
6. 写 dataset construction protocol。
7. 写 badcase lifecycle。
8. 完成 runtime domain alignment decision：确认后续 formal eval 使用 `doc2dial_aligned_runtime`，legacy demo 另轨保留。

验收：

- 不改任何代码。
- 不建新数据。
- 所有已有 eval 都能归类。
- 每个 eval 的 claim boundary 清楚。
- 每个 eval layer 都知道 prediction / trace / score 应输出什么。
- 明确哪些现有 report 属于 `legacy_runtime_result`，哪些未来要重跑为 aligned baseline。

不能碰：

- runtime 行为本身
- training data
- eval data
- reports 原文件

### 18.2 第二周：Runtime Domain Alignment Gate

做：

1. 准备 aligned runtime profile。
2. 确认 `domain_config_dir` 指向 `dmv/ssa/studentaid/va` canonical config。
3. 补齐 `dmv/va` 作为 runtime domain 所需的最小 routing metadata。
4. 确认 aligned corpus snapshot 和 Doc2Dial gold retrieval corpus 一致。
5. 运行最小 smoke，只验证 runtime 能加载四域，不产出正式质量结论。

验收：

- runtime 能加载 `dmv/ssa/studentaid/va` 四域。
- `domain_set_id = doc2dial_aligned_v1`。
- smoke report 标注为 `smoke_only`。
- legacy runtime profile 仍可保留，但不进入主 scorecard。

不能碰：

- 不重写主 agent 逻辑。
- 不迁移训练数据。
- 不把 smoke 当正式 baseline。
- 不删除 legacy curated domains。

### 18.3 第三周：Thin Vertical Slice

做：

1. 每层选 3-5 条已有 case，不创建正式新数据集。
2. 手动或脚本化映射成统一 envelope。
3. 生成 prediction stub。
4. 生成 score stub。
5. 输出一份 mini scorecard。

最低覆盖：

```text
E1 Router
E2 Retrieval
E4 Generation
E7 End-to-End
```

验收：

- 每条 case 能从 case -> prediction -> trace -> score -> report 串起来。
- 每条 score 能回到原始 case 和 run manifest。
- mini scorecard 能显示 dataset composition 和 claim boundary。
- thin slice 使用 aligned runtime；如果使用 legacy runtime，必须标为 legacy smoke，不进入主 scorecard。

不能碰：

- 不改 runtime。
- 不创建正式 dataset。
- 不把 stub score 当真实评测结果。
- 不把 thin slice claim 成完整平台。

### 18.4 第四周：统一报告和只读 runner 包装

做：

1. 设计 unified report template。
2. 增加只读汇总脚本或手动报告。
3. 将已有 report 映射到 scorecard。
4. 输出第一版 project eval scorecard。

验收：

- 不改变单个 eval runner 的逻辑。
- 汇总结果能追溯到原始 report。
- 每个指标都有来源文件。
- 每个 report 显示 run manifest、dataset composition、gate status。

不能碰：

- 不重写 runner。
- 不改历史指标。
- 不把缺失指标填成 0 或手工猜测。

### 18.5 第五周：补齐最小数据缺口

做：

1. 找出哪个 layer 最缺正式 eval。
2. 优先补 boundary / regression，而不是盲目扩量。
3. 每补一个 case 都写 construction_method、label_strength、provenance。
4. 建立 badcase inbox。
5. 给新 eval set 写 dataset card。

验收：

- 新增 case 只进入 dev、boundary candidate、challenge candidate 或 regression candidate。
- 每条 case 可解释来源。
- 每条 generated / derived case 完成 QA checklist。
- 不污染 heldout/hidden。

不能碰：

- 不直接把 failure case 加训练。
- 不把 synthetic case 直接当 hidden。
- 不为了指标好看删除 hard case。
- 不让同一 `case_family_id` 跨 split。

### 18.6 第六周：LangGraph eval flow 原型

做：

1. 只编排 eval，不改 runtime。
2. 定义 graph state。
3. 把现有 scorer 接成节点。
4. 输出 badcase routing report。

验收：

- classic eval 和 graph eval 同样 case 下分数一致。
- 每条失败有 route_decision。
- graph 没有开放式循环。
- graph state 使用 Phase 2 的统一 contract。

不能碰：

- 不把 LangGraph 作为默认主链路。
- 不自动触发训练。
- 不自动改数据集。

## 19. 面试可解释版本

可以这样解释：

> 我后来把项目的评测从单点指标重构成链路级 eval。Router 单独看 domain/fallback，retrieval 单独看 gold evidence hit，rerank 单独看 MRR 和 top1 改善，generation 单独看 groundedness、unsupported claim 和 clarification，tool policy 单独看 tool/no-tool 决策，review-loop 单独看能否拦截 unsupported draft，最后 end-to-end eval 看用户任务是否完成。这样每个失败都能归因到具体模块，而不是只看一个总分。

关于 badcase 回流：

> badcase 不会直接进入训练。我会先进入 inbox，保留 trace，再做去重、失败归因、source-check，然后决定进入 regression、boundary、retrieval hard set、generation repair candidate 或 preference candidate。heldout 和 hidden set 不直接回流训练，避免 benchmark contamination。

关于数据集构建：

> 我把 eval 数据分成 Doc2Dial-native、Doc2Dial-derived rewrite、source-curated、synthetic 和 badcase-mined 几类。Doc2Dial 原生 case 可以用于 strict single gold-span retrieval；只有 label-preserving rewrite 才能继承原 gold span。凡是加入条件、改变意图、需要多证据、需要澄清或变成不可回答的 case，都必须重新 source-check，或者只作为 behavior/rubric eval。所有派生样本按 case_family_id 做 split，避免原始样本和改写样本跨 dev/heldout/hidden 泄漏。

关于 LangGraph：

> 我不会为了框架而把当前短链路强行迁到 LangGraph。LangGraph 更适合状态编排，所以我会先把它用于 eval orchestration 和 badcase workflow：每个节点负责一层评分，条件边负责把失败路由到不同 badcase pool。等多轮澄清、retry、human approval 这些状态流稳定出现，再考虑主 runtime 迁移。

## 20. 完成定义

本评测体系第一版完成的标准：

1. 所有已有 eval 资产完成归类。
2. 七层 eval matrix 完成。
3. Eval run contract 完成，包括 case、prediction、trace、score、manifest。
4. 统一 case schema 完成，采用公共 envelope + layer-specific label。
5. split policy 完成，支持 family-level contamination control。
6. dataset construction protocol 和 dataset card 模板完成。
7. failure taxonomy 与 badcase lifecycle 完成。
8. 每层都有指标、验收标准和禁止事项。
9. 至少一份 mini scorecard 能从已有 case 串通 case -> prediction -> trace -> score -> report。
10. 至少一份 project eval scorecard 能从已有 report 生成或手动汇总。
11. 能清楚说明哪些 claim 已验证，哪些只是下一步设计。

第一版未完成前，不应 claim：

- 完整工业级 eval platform 已建成。
- LangGraph 自动回流已上线。
- 四域训练/泛化已充分验证。
- hidden set 或 challenge set 已完成严格防污染治理。
- badcase 已能自动转训练并安全提升模型。
- 所有 generated / derived eval set 都已完成 source-check。
- 已经拥有统计充分的大规模工业 benchmark。
