# Iter 03：统一总架构图

## 1. 本轮目标

关闭 backlog 中的 P0 缺口：缺统一总架构图。

本轮要解决的问题是：训练闭环图和系统流程图原本分开存在，面试时不够直观地解释“为什么 routed-agent 是训练主线之后的工程扩展，而不是另一个项目”。

## 2. 预期面试收益

- 3 分钟讲稿可以用一张图串起训练、评测、证据和 agent 扩展。
- 面试官问“这是不是两个项目”时，可以直接指向统一架构。
- 面试官问“agent 扩展和前面训练有什么关系”时，可以说明能力迁移路径。

## 3. 成功标准

- 新增一张统一总架构图
- 图中同时包含训练主线、证据控制面和 routed-agent 扩展
- 手册、面试索引、backlog 都同步更新
- 明确写出这张图不能夸大的边界

## 4. 这一步改了什么

- 新增 `docs/unified_architecture.md`
- 新增 `reports/iteration_logs/iter_03.md`
- 更新 `README.md`
- 更新 `docs/project_handbook.md`
- 更新 `docs/verification_matrix.md`
- 更新 `docs/interview_gap_backlog.md`
- 更新 `reports/interview/README.md`
- 更新 `reports/interview/面试Q&A.md`
- 更新 `reports/interview/美团JD对齐评估与收口建议.md`

## 5. 距离面试要求还差什么

本轮关闭了“缺统一总架构图”，但仍没关闭：

1. `langchain + local-model` 正式验证
2. clean-room install 验证
3. routed-agent 边界 case 和失败 case 系统化

## 6. 这一步对应的学习 / 面试要点是什么

- 学习要点：
  - 架构图不是为了显得复杂，而是为了清楚表达数据、训练、评测、证据和运行时的关系。
  - 面试项目需要一张“总图”，再用局部图解释细节。
  - 图里的每条箭头都应该能解释成真实实现或真实证据，不能只画愿景。

- 面试要点：
  - 训练主线解决“能力怎么来、怎么验证、什么时候停”
  - agent 扩展解决“能力怎么迁移到系统链路”
  - verification matrix 解决“哪些 claim 可以讲、哪些还不能讲”

## 7. 自审结论

这张图可以作为项目讲解的第一张图，但不能替代验证矩阵。它说明系统关系，不证明所有能力都已生产级验证。

## 8. 下一轮建议

下一轮优先做：

1. `langchain + local-model` 正式验证
2. clean-room install 验证

如果 local-model 路径受硬件或模型加载时间影响，则先补 routed-agent 边界 case。
