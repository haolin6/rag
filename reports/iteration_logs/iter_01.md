# Iter 01：文档控制面建立与双主线叙事收口

## 1. 本轮目标

建立第一版“面试级文档控制面”，把当前项目从分散报告整理成一套可读、可证、可讲、可审的系统。

本轮不继续扩功能，优先解决以下问题：

- 没有统一总手册
- 没有 claim 级验证矩阵
- 面试材料明显偏训练主线
- 训练主线与 routed-agent 扩展没有被讲成同一个项目故事

## 2. 预期面试收益

- 让项目介绍从“很多实验记录”变成“有主线、有边界、有扩展”的完整叙事
- 让每个关键指标都能追溯来源，减少面试时被问穿的风险
- 让 routed-agent 与 LangChain 扩展变成训练闭环之后的自然演进，而不是额外拼出来的第二项目

## 3. 成功标准

- 新读者只看总手册就能理解项目全貌
- `README / project_handbook / interview README / 30秒 / 90秒 / 3分钟 / Q&A / 简历项目最终版` 口径一致
- 至少产出一份明确区分 `verified / partial / unverified` 的验证矩阵
- 至少产出一份明确记录剩余缺口的 backlog

## 4. 这一步改了什么

### 4.1 新增核心文档

- `docs/project_handbook.md`
- `docs/verification_matrix.md`
- `docs/interview_gap_backlog.md`
- `reports/iteration_logs/iter_01.md`

### 4.2 重写与同步的面试材料

- `reports/interview/README.md`
- `reports/interview/30秒版项目介绍.md`
- `reports/interview/90秒版项目介绍.md`
- `reports/interview/3分钟版项目讲稿.md`
- `reports/interview/面试Q&A.md`
- `reports/interview/简历项目最终版.md`
- `reports/interview/claim_boundary_cheat_sheet.md`
- `README.md`

## 5. 距离面试要求还差什么

本轮没有关闭的关键缺口：

1. 还没有正式依赖 manifest
2. `langchain + local-model` 还没有正式验证
3. 还缺一张把训练闭环与 agent 扩展串起来的总架构图
4. routed-agent 的边界失败案例还不够系统

这些都已经进入 `docs/interview_gap_backlog.md`。

## 6. 这一步对应的学习 / 面试要点是什么

- 学习要点：
  - 项目不只是“做了什么”，还要能区分“已验证什么、没验证什么”
  - 训练主线与 agent 扩展不应该被讲成两个互不相关的项目
  - 面试里最危险的是 claim 漂移，而不是项目边界本身

- 面试要点：
  - 主叙事是训练与评测闭环
  - 扩展叙事是 routed-agent 与 LangChain 对照
  - 当前最有价值的负结论之一是“为什么现在不该进 RL”

## 7. 文档修订清单

- 总览入口由 `README + reports/interview/README` 双入口组成
- `project_handbook` 负责统一叙事
- `verification_matrix` 负责管理 claim 与证据
- `interview_gap_backlog` 负责管理下一轮选题

## 8. 自审结论

### 8.1 本轮做对了什么

- 没有急着继续扩功能，而是先把现有事实整理成面试可讲形态
- 明确写出了不能讲的边界，降低后续面试失真风险
- 把 routed-agent 与 LangChain 从“附加功能”提升成“工程扩展证据”
- 对主动对外口径做了二次收紧：不再把 `human_agreement_with_judge = 1.0` 当作主指标，并把旧专题稿标成历史附录

### 8.2 本轮仍然保守的地方

- 没有补依赖 manifest
- 没有补 `langchain + local-model` 验证
- 没有补统一总架构图

这不是遗漏，而是刻意留给下一轮最小高价值补强。

## 9. 下一轮建议

下一轮优先做：

1. 正式依赖 manifest
2. `langchain + local-model` 验证

如果时间还有余量，再补统一总架构图。
