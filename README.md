# Public Service Policy Routed Agent

面向面试展示的公共服务政策问答 Agent 项目。当前目标是跑通一个证据可追踪、可评测、可复现的四域 routed-agent demo，而不是包装成生产级多 Agent 平台。

## 项目定位

本仓库围绕公共服务政策问答场景，演示以下能力：

- 四域路由：`studentaid`、`ssa`、`irs`、`medicare`
- 本地 RAG 检索、引用生成、fallback / clarification
- CLI eval runner 与 FastAPI + static Web demo
- Draft answer 之后的 deterministic review loop
- 可选的 LangChain agent backend、sentence-transformers 检索、本地 HF 模型回答模式

默认公开仓库配置使用 TF-IDF 检索、template response generator 和 deterministic reviewer agents，不需要本地模型权重、API key 或训练 checkpoint。

## 架构

运行链路：

```text
User -> Domain Router -> Domain Agent -> RAG / Tool Policy -> Draft Answer
```

Review 链路：

```text
Draft Answer -> Evidence Researcher -> Citation Verifier -> Risk Reviewer -> Coordinator -> Final Answer
```

当前 reviewer 是确定性规则/模板代理，适合做可解释的演示和评测基线；它们不是生产环境中的自治工作流节点。

## 目录结构

```text
configs/        Runtime and domain configs
data/           Curated eval, knowledge, SFT, and preference samples
docs/           Design notes, verification matrix, and runbooks
demos/          Demo cases
reports/        Small summary reports and evidence artifacts
scripts/        Reproducibility and audit helpers
src/            Runtime, RAG, agents, review loop, eval runners, Web app
tests/          Focused regression tests
web/static/     Browser demo assets
```

Large local assets such as `models/`, `saves/`, `.venv*/`, `repos/`, `data/raw/`, and large experiment traces are intentionally ignored by Git. See [docs/github_upload_checklist.md](docs/github_upload_checklist.md).

## Quick Start

Create a clean Python 3.10 environment:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements-runtime.txt
```

Run a single reviewed answer with the GitHub-safe default config:

```powershell
python -m src.runtime.cli chat --review-loop --query "Medicare Part B late enrollment penalty 晚注册会不会有罚金？"
```

Run the review-loop evaluation:

```powershell
python -m src.runtime.cli eval-review
```

Start the Web demo:

```powershell
python -m uvicorn src.web.app:app --host 127.0.0.1 --port 8000
```

Then open `http://127.0.0.1:8000`.

## Runtime Profiles

The default config is intentionally lightweight:

- `configs/runtime/default.yaml`
  - TF-IDF retrieval
  - no reranker
  - template response mode
  - no model weights required

For local experiments with ignored model assets, use:

- `configs/runtime/local_full.yaml`
  - hybrid retrieval
  - local sentence-transformers model
  - local cross-encoder reranker
  - optional local HF model path

Example:

```powershell
python -m src.runtime.cli chat --runtime-config configs/runtime/local_full.yaml --query "IRS payment plan 有哪些类型？"
```

## Verification

Recommended smoke checks before claiming the project works:

```powershell
python -m pip install -r requirements-dev.txt
python -m src.runtime.cli eval-review --embedding-backend tfidf --agent-backend native --response-mode template
python -m src.runtime.cli chat --review-loop --embedding-backend tfidf --agent-backend native --response-mode template --query "Medicare Part B late enrollment penalty 晚注册会不会有罚金？"
python -m pytest tests
```

The review-loop override claim should be grounded in:

- `data/eval/multiagent_review_v1.jsonl`
- `reports/multiagent_review_v1_report.csv`

## Claim Boundaries

Safe to claim:

- four-domain routed-agent demo
- local RAG with citations, fallback, CLI eval, and Web demo
- deterministic multi-agent review loop baseline
- optional LangChain and dense-retrieval comparison paths

Do not claim:

- production-grade multi-agent platform
- online training or full RL training
- strict broad-domain generalization beyond local eval sets
- external expert review when the evidence is assistant-assisted or deterministic

## License

No license has been selected yet. Add a license before publishing if you want others to reuse the code under explicit terms.
