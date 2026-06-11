# AGENTS.md

This repo is an interview-oriented public-service policy agent project. Keep claims evidence-bound.

## Current Architecture

- Runtime path: `User -> Domain Router -> Domain Agent -> RAG / Tool Policy -> Draft Answer`.
- Review path: `Draft Answer -> Evidence Researcher -> Citation Verifier -> Risk Reviewer -> Coordinator -> Final Answer`.
- Domains: `studentaid`, `ssa`, `irs`, `medicare`.
- Default stack: TF-IDF router/retrieval, template response generator, deterministic review agents.
- Optional stack: `sentence-transformers` retrieval, LangChain agent backend, local HF model response mode.

## Safe Claims

- You may claim a four-domain routed-agent demo with RAG, fallback, citations, CLI, eval runners, and a FastAPI/static Web demo.
- You may claim a multi-agent review loop if you also state that the current reviewers are deterministic reviewer agents, not autonomous production workers.
- You may claim reviewer override behavior only with evidence from `data/eval/multiagent_review_v1.jsonl` and `reports/multiagent_review_v1_report.csv`.

## Unsafe Claims

- Do not claim production-grade multi-agent platform.
- Do not claim online training, full RL training, or a large-model training system is required for this stage.
- Do not claim strict multi-domain generalization beyond the small local eval sets.
- Do not claim external expert review when the evidence is assistant-assisted or deterministic.

## Verification Commands

Use the project venv that has runtime dependencies installed:

```powershell
.venv_full_ml_cleanroom\Scripts\python.exe -m src.runtime.cli eval-review --embedding-backend tfidf --agent-backend native --response-mode template
.venv_full_ml_cleanroom\Scripts\python.exe -m src.runtime.cli chat --review-loop --embedding-backend tfidf --agent-backend native --response-mode template --query "Medicare Part B late enrollment penalty 晚注册会不会有罚金？"
.venv_full_ml_cleanroom\Scripts\python.exe -m uvicorn src.web.app:app --host 127.0.0.1 --port 8000
```

## Development Rules

- Prefer adding eval cases before claiming quality improvements.
- Keep new changes scoped to the routed-agent, review-loop, Web demo, or documentation boundary unless the user asks for broader refactors.
- If a stronger API model is added later, put it behind a backend interface and compare it against the deterministic reviewer baseline.
