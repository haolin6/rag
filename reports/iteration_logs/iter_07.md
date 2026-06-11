# Iter 07：LangChain vs LangGraph 标准答法

## 1. 本轮目标

关闭 backlog 中的 P1 缺口：LangChain vs LangGraph 的标准答法尚未系统化。

## 2. 预期面试收益

- 面试官问“为什么不用 LangGraph”时，有固定答法。
- 能体现框架选型不是追热点，而是基于链路复杂度和状态需求。
- 能把当前 LangChain 接入边界讲清楚：组件层，不是顶层控制面。

## 3. 成功标准

- 新增独立取舍说明文档
- Q&A 同步更新
- backlog 移除对应缺口
- verification matrix 增加取舍文档 evidence

## 4. 这一步改了什么

- 新增 `docs/langchain_vs_langgraph_decision.md`
- 新增 `reports/iteration_logs/iter_07.md`
- 更新 `reports/interview/README.md`
- 更新 `reports/interview/面试Q&A.md`
- 更新 `docs/interview_gap_backlog.md`
- 更新 `docs/verification_matrix.md`

## 5. 距离面试要求还差什么

仍然没关闭：

1. `langchain + local-model` full eval
2. routed-agent 第二批边界 case
3. full ML stack clean-room install
4. 面试材料的 20 秒 / 60 秒迁移答法还可以继续压缩

## 6. 这一步对应的学习 / 面试要点是什么

- 学习要点：
  - LangChain 是组件组合层，LangGraph 是状态编排层。
  - 当前项目链路短、状态简单，所以先用 LangChain 更合理。
  - 当出现多轮澄清、retry / repair、人类审批、checkpoint 时，再上 LangGraph。

- 面试要点：
  - 可以讲 LangChain backend 已经实际跑通。
  - 不能讲已经做完 LangGraph 版本。
  - 最稳妥的说法是：保留自建 router / registry / eval，把 LangChain 接在 retriever / prompt chain。

## 7. 自审结论

这轮补齐的是讲解缺口，不是新增运行能力。它的价值在于把框架取舍从口头判断变成可复用面试材料。

## 8. 下一轮建议

下一轮优先做：

1. `langchain + local-model` curated eval
2. 第二批 routed-agent boundary cases
