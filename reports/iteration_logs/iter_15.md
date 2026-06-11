# Iteration 15：英文版简历项目描述与英文 Pitch

## 1. 本轮目标

本轮选择 backlog 中的 P1 缺口：英文版简历项目描述未派生。

目标不是逐句翻译中文讲稿，而是派生一份能直接用于英文简历、recruiter screen 和英文技术面试的材料。

## 2. 为什么这一轮值得先做

项目当前中文材料已经比较完整，但如果投递英文 JD 或遇到英文面试，仍缺一套短、准、边界清楚的英文口径。

这个缺口会影响面试表达，而不是运行能力本身。它适合在第三批 boundary eval 收口后处理，因为此时 routed-agent、LangChain local-model、clean-room 和 5 分钟 demo 的证据链已经更完整。

## 3. 本轮调整了什么

- 新增 `reports/interview/english_resume_and_pitch.md`
- 更新 `reports/interview/README.md`
- 更新 `docs/interview_gap_backlog.md`
- 更新 `docs/project_handbook.md`
- 更新 `docs/verification_matrix.md`
- 更新 `README.md`
- 更新 `reports/interview/面试Q&A.md`

## 4. 这一步对应的学习/面试要点

- 英文材料不能简单堆技术名词，要先给出 project framing，再给出 evidence-backed bullets。
- `routed-agent + RAG` 要讲成训练能力的工程迁移，而不是另一个无关项目。
- 简历里可以写 metric，但不能把教学级 eval 包装成生产质量验证。
- `did not proceed to RL` 要主动讲成 gate-driven engineering decision，而不是短板回避。

## 5. 还差什么

本轮关闭英文材料缺口，但仍未关闭：

- 人工偏好或更大规模自然问法质量审查。
- 统一依赖、评测和现场 demo 的脚本化封装。
- 完整 LlamaFactory 端到端训练 clean-room 复现。

## 6. 自审结论

本轮没有新增代码能力，也不应该在验证矩阵中写成模型或 runtime claim。它的价值是把已有证据转成英文可讲材料，并保留不可 claim 边界。

英文稿中明确写了不能声称：完成 RL、生产级多 agent 平台、严格多 domain 泛化、语音/多模态/预训练。
