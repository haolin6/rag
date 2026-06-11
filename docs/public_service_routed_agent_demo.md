# Public Service Routed Agent Demo

## 目标

这套 demo 把当前项目从 `studentaid` 单域训练/评测闭环，扩展成一个四域的 routed agent：

- `studentaid`
- `ssa`
- `irs`
- `medicare`

第一版目标是学习：

- domain router
- RAG 检索与引用
- fallback / clarification
- 可解释 trace

而不是直接做生产级多 agent 平台。

## 架构

固定链路：

`User Query -> Domain Router -> Domain Agent -> Final Answer / Clarification`

其中：

- `Domain Router`
  - 只判断进入哪个领域
- `Domain Agent`
  - 负责本领域检索、澄清和回答
- `Fallback Agent`
  - 在低置信度、跨域、证据不足时触发

`studentaid` 额外复用了现有 `tool / no-tool` 规则路由逻辑，用作二级策略样板。

## 命令

单次对话：

```powershell
C:\Users\haolin6\anaconda3\envs\minimind\python.exe -m src.runtime.cli chat --mode routed --query "Medicare Part B 晚注册会罚钱吗？" --debug
```

Router 评测：

```powershell
C:\Users\haolin6\anaconda3\envs\minimind\python.exe -m src.runtime.cli eval-router
```

Agent 评测：

```powershell
C:\Users\haolin6\anaconda3\envs\minimind\python.exe -m src.runtime.cli eval-agent
```

LangChain 对照版：

```powershell
C:\Users\haolin6\anaconda3\envs\minimind\python.exe -m src.runtime.cli chat --agent-backend langchain --mode routed --query "IRS payment plan 有哪些类型？" --debug
```

## 检索后端

默认走本地优先策略：

- 如果你提供本地 `sentence-transformers` 模型路径，可切到 dense retrieval
- 否则自动退回 `tfidf char-ngram` 检索，确保 demo 在离线环境也能跑

示例：

```powershell
C:\Users\haolin6\anaconda3\envs\minimind\python.exe -m src.runtime.cli chat --mode routed --embedding-backend tfidf --query "IRS payment plan 有哪些类型？"
```

## LangChain 接入边界

这版代码现在支持两条并行链路：

- `--agent-backend native`
  - 原生实现，直接调用本地 retriever 和 generator
- `--agent-backend langchain`
  - 保留自建 `router / registry / trace`
  - 把 `retriever + prompt chain` 改成 LangChain 组件

这能让你对照学习：

- 哪些部分值得自己掌控
- 哪些部分适合交给 LangChain 封装

如果后续要继续深入，建议优先把 LangChain 接在：

- prompt 组合
- retriever 封装
- runnable-style 调用链

不要一开始把顶层路由完全交给框架。

## Review Loop 与 Web Demo

新增 review loop 后，默认演示链路可以升级为：

```text
User Query -> Domain Router -> Domain Agent -> Draft Answer -> Review Agents -> Final Answer
```

命令行演示：

```powershell
.venv_full_ml_cleanroom\Scripts\python.exe -m src.runtime.cli chat --review-loop --embedding-backend tfidf --agent-backend native --response-mode template --query "Medicare Part B late enrollment penalty 晚注册会不会有罚金？"
```

Review 评测：

```powershell
.venv_full_ml_cleanroom\Scripts\python.exe -m src.runtime.cli eval-review --embedding-backend tfidf --agent-backend native --response-mode template
```

Web demo：

```powershell
.venv_full_ml_cleanroom\Scripts\python.exe -m uvicorn src.web.app:app --host 127.0.0.1 --port 8000
```

浏览器访问 `http://127.0.0.1:8000`。当前 Web 层展示 router decision、final answer、citations 和 review trace。
