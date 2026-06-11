# LangChain vs LangGraph 取舍说明

这份文档用于回答面试中的常见追问：为什么当前项目接了 LangChain，但没有直接把顶层架构迁到 LangGraph。

## 1. 当前项目的实际链路

当前四域 routed-agent 的主链路是：

`User Query -> Domain Router -> Domain Agent -> RAG Retriever -> Answer / Clarification`

这个链路有几个特点：

- 步数短
- 状态简单
- 不需要长时间运行
- 不需要 checkpoint / resume
- 不需要人工审批节点
- 不需要多个 agent 循环协作

因此当前最需要学习和验证的是：

- retriever 怎么封装
- prompt chain 怎么组织
- native backend 和 LangChain backend 怎么对照
- 顶层 router 和 verification matrix 怎么保留自控

## 2. 为什么当前用 LangChain

LangChain 在这个项目里承担的是组件层职责：

- 包装 retriever
- 组织 prompt
- 用 runnable chain 串起 retrieval 与 answer generation
- 和 native backend 做对照

当前已经验证：

- `eval-agent --agent-backend langchain --embedding-backend tfidf`
- `chat --agent-backend langchain --response-mode local-model`

这说明 LangChain 已经被接入真实路径，而不是只停留在概念层。

## 3. 为什么现在不直接上 LangGraph

当前不直接上 LangGraph，不是因为 LangGraph 不重要，而是因为项目当前还没有复杂到需要它。

LangGraph 更适合这些场景：

- 多节点状态图
- 长流程 checkpoint / resume
- human-in-the-loop
- planner / executor / reviewer 多角色协作
- 工具调用失败后的 retry / repair loop
- 需要显式管理状态转移和循环边

如果现在直接上 LangGraph，面试里反而容易被追问：

- 为什么这么短的链路需要状态图？
- 你的 graph 状态到底解决了什么问题？
- 你是不是为了用框架而用框架？

所以当前更稳妥的工程判断是：

> 顶层控制面保持自建，LangChain 只接在 retriever / prompt chain 组件层；等出现多步状态、人工介入或复杂 retry loop，再迁到 LangGraph。

## 4. 什么时候会升级到 LangGraph

如果下一阶段要做下面任一能力，就值得引入 LangGraph：

| Trigger | 为什么需要 LangGraph |
| --- | --- |
| `clarify -> user reply -> reroute -> answer` 多轮状态流 | 需要显式保存澄清前后的状态 |
| tool call 失败后的 retry / repair | 需要条件边和失败恢复 |
| human approval | 需要中断、恢复、人工节点 |
| planner / domain agent / reviewer 多节点协作 | 需要图式编排，而不是单链路调用 |
| 长时间运行任务 | 需要 checkpoint 和可恢复执行 |

## 5. 面试标准答法

短版：

> 我当前用 LangChain，不直接上 LangGraph，是因为这版链路还是 router -> domain agent -> retrieval -> answer，状态很短。我希望先把 RAG、retriever、prompt chain 和 backend 对照学清楚，同时保留自建 router 和 verification matrix。等项目进入多步状态、人工介入或 retry / repair loop，再引入 LangGraph 会更合理。

长版：

> LangChain 和 LangGraph 的边界我会这样理解：LangChain 更适合组件组合，比如 retriever、prompt、tool adapter、runnable chain；LangGraph 更适合状态编排，比如多节点、多轮、checkpoint、human-in-the-loop。我的项目当前已经有自建 router、registry、fallback 和 eval，所以我没有把顶层控制直接交给框架，而是只把 LangChain 接到 retriever / prompt chain 这一层。这样既能学习 LangChain，又不会过早引入状态图复杂度。

## 6. 不能夸大的内容

- 不能说已经完成 LangGraph 版本。
- 不能说当前系统已经有生产级多 agent graph。
- 不能说 LangChain backend 完全替代 native backend。
- 可以说：当前已完成 LangChain 组件层对照，LangGraph 是下一阶段状态编排选型。
