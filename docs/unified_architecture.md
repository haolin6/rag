# 统一总架构图

这张图用于面试时解释项目为什么不是两个松散小项目。主叙事是训练与评测闭环，扩展叙事是把已经拆清楚的能力迁移到四域 routed-agent 工程里。

```mermaid
flowchart LR
    subgraph Train["训练与评测主线"]
        A["Doc2Dial studentaid / failure cases"] --> B["Grounded SFT 数据"]
        B --> C["round4 SFT 主基座"]
        C --> D["Preference pairs"]
        D --> E["round4 SFT + DPO 分支"]
        C --> F["Tool decision data"]
        F --> G["tool_router_sft_v2"]
        C --> H["heldout / challenge / pairwise / best-of-8"]
        E --> H
        G --> H
        H --> I["alignment scorecard"]
        I --> J{"promotion gate"}
        J --> K["当前结论：不进入 RL"]
    end

    subgraph Evidence["证据与文档控制面"]
        L["reports/*.json / *.csv / *.md"]
        M["verification_matrix.md"]
        N["project_handbook.md"]
        O["interview materials"]
    end

    subgraph Agent["四域 routed-agent 工程扩展"]
        P["User Query"] --> Q["Domain Router"]
        Q --> R["Domain Agent"]
        R --> S["RAG Retriever"]
        S --> T["Citation-grounded Answer"]
        R --> U["Fallback / Clarification"]
        V["native backend"] --> R
        W["langchain backend"] --> R
    end

    H --> L
    L --> M
    M --> N
    N --> O
    J --> Q
    G --> Q
    C --> R
```

## 怎么讲这张图

第一层是训练主线。项目先在 `studentaid` 上把 grounded answer、DPO preference、tool decision 拆成三条能力线，再用 heldout、challenge、pairwise、best-of-8 和 scorecard 做 gate。

第二层是证据控制面。所有能写进简历和讲稿的 claim，都要能回到 `reports/` 或 `verification_matrix.md`，避免把设计想法讲成已验证事实。

第三层是工程扩展。四域 routed-agent 不是替代训练主线，而是把前面拆出来的能力迁移到系统链路里：先分域，再检索，再回答或澄清，并保留 `native / langchain` 两条 backend 对照。

## 面试中的一句话

可以这样讲：

> 这个项目的核心不是“训练一个模型再写一个 demo”，而是先用训练与评测把能力拆清楚，再把这些能力迁移到 routed-agent 运行时里，并用验证矩阵约束每个 claim 的证据边界。

## 不能从这张图夸大的内容

- 不能说已经完成 RL 训练；当前 gate 结论是先不进入 RL。
- 不能说 routed-agent 已经是生产级多 agent 平台；当前是教学级四域工程 demo。
- 不能说训练主线已经完成严格多 domain 泛化；最强训练证据仍是 `studentaid` 单域。
