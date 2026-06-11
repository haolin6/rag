# Iteration 10：训练主线到 Routed-Agent 的迁移答法压缩

## 1. 本轮目标

本轮选择 backlog 中的 P1 缺口：面试材料对“为什么从训练扩展到 agent”解释还可以更清晰。

目标不是新增 runtime 功能，而是把一个高频追问压缩成可直接复述的标准答法：

> 如果扩到 4 个 domain，应该各训一个模型，还是做分路由 RAG Agent？

## 2. 为什么这一轮值得先做

这个问题会直接影响项目是否被听成“两段无关经历”：

- 如果只讲训练，面试官会追问系统落地。
- 如果只讲 agent，训练主线的 SFT / DPO / router 证据会被弱化。
- 如果说“四个 domain 都要训练”，又容易把当前未验证的跨 domain 训练泛化说过头。

因此本轮把标准口径固定为：

> 四域扩展 v1 采用 `Domain Router + Per-domain RAG + Fallback`，训练保留为评测驱动的 targeted enhancement。

## 3. 本轮调整了什么

- 新增 `reports/interview/训练到Agent迁移答法.md`
- 更新 `docs/project_handbook.md`
- 更新 `docs/verification_matrix.md`
- 更新 `docs/interview_gap_backlog.md`
- 更新 `reports/interview/README.md`
- 更新 `reports/interview/30秒版项目介绍.md`
- 更新 `reports/interview/90秒版项目介绍.md`
- 更新 `reports/interview/3分钟版项目讲稿.md`
- 更新 `reports/interview/面试Q&A.md`

## 4. 文档修订

本轮新增的标准材料包含：

- 20 秒答法
- 60 秒答法
- 120 秒答法
- 四域是否各训模型的决策表
- 可以讲 / 不能讲边界
- 当前可引用证据

`verification_matrix` 中新增的 claim 是：

> 四域扩展 v1 采用分路由 RAG Agent，而不是四个 domain 各自训练模型。

这个 claim 是架构取舍 claim，不是训练结果 claim；它不能被误读为“已经完成严格多 domain 训练泛化”。

## 5. 面试问答变化

新增 Q&A：

> 四个 domain 为什么不各训一个模型？

标准回答要点：

- 政策 domain 的核心难点是知识更新、证据引用和边界澄清。
- v1 用 RAG 管知识，用 router 管分域，用 fallback 管低置信度。
- 训练后置为 targeted enhancement，而不是为了扩 domain 盲训。

## 6. 还差什么

本轮关闭了“迁移答法不够清晰”的 P1 缺口，但仍未关闭：

- full ML stack clean-room install 未验证。
- 更大规模 local-model 质量评测未做。
- 第三批自然语言 paraphrase boundary cases 未补。
- 5 分钟现场 demo 脚本仍未形成。

## 7. 自审结论

本轮没有新增夸大 claim。新增材料明确区分了：

- `verified`：四域 routed-agent demo、RAG、LangChain 对照、boundary eval。
- `architecture decision`：四域扩展 v1 选择 routed-agent + RAG。
- `unverified`：四个 domain 分别训练、严格多 domain 训练泛化、生产级多 agent 平台。

结论：本轮是有效的面试材料补强，但 goal 仍未完成，因为环境重型复现和更大规模质量验证仍有缺口。
