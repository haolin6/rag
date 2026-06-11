# Iteration 13：5 分钟现场演示脚本

## 1. 本轮目标

本轮选择 backlog 中的 P1 缺口：5 分钟现场 demo 脚本未形成。

目标是把已有证据链整理成一个面试现场可执行的演示顺序，而不是继续新增 runtime 功能。

## 2. 为什么这一轮值得先做

当前项目已经有：

- 训练主线证据。
- 四域 routed-agent CLI。
- runtime 与 full ML clean-room 验证。
- 32-case `langchain + local-model` quality eval。
- claim boundary cheat sheet。

但如果现场演示没有顺序，容易出现两个风险：

- 只跑 CLI，训练主线证据被弱化。
- 只讲报告，agent 工程能力不够直观。

因此本轮把“先讲什么、跑什么、展示什么、哪些不能说”固定下来。

## 3. 本轮调整了什么

- 新增 `reports/interview/5分钟现场演示脚本.md`
- 更新 `reports/interview/README.md`
- 更新 `docs/project_handbook.md`
- 更新 `docs/verification_matrix.md`
- 更新 `docs/interview_gap_backlog.md`

## 4. 演示脚本结构

5 分钟主线：

1. 项目一句话定位。
2. 训练主线证据。
3. 四域 routed-agent 单域命中 CLI。
4. fallback / 边界澄清 CLI。
5. `langchain + local-model` quality eval 自我修正。
6. claim boundary 收口。

保留一个 2 分钟压缩版，用于面试时间不足时快速展示。

## 5. 还差什么

本轮关闭了现场 demo 脚本缺口，但仍未关闭：

- 第三批自然语言 paraphrase boundary cases。
- 英文版简历项目描述。
- 统一依赖与验证的一键脚本封装。
- 人工偏好或更大规模自然问法质量审查。

## 6. 自审结论

本轮没有新增模型能力 claim。它是面试交付材料，作用是把已经验证的事实串成现场可讲路径。

边界：脚本中的 CLI 命令仍依赖本机 workspace、venv 和模型权重；如果面试现场不适合加载本地模型，应展示已落盘的 local-model 质量报告，而不是临场硬跑。
