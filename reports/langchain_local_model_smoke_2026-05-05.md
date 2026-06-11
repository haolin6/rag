# LangChain Local-Model Smoke 2026-05-05

## 1. Purpose

This report verifies that the routed-agent LangChain backend can call the local model answer generator with `response-mode local-model`.

This is a path smoke, not a full quality evaluation.

## 2. Command

```powershell
C:\Users\haolin6\anaconda3\envs\minimind\python.exe -m src.runtime.cli chat --agent-backend langchain --response-mode local-model --embedding-backend tfidf --mode routed --query "Medicare Part B 晚注册会不会罚钱？" --debug
```

## 3. Initial Failures and Fixes

### Failure 1: local model was not loaded on LangChain path

Observed error:

```text
AttributeError: 'NoneType' object has no attribute 'apply_chat_template'
```

Root cause:

- `LangChainDomainAgent` calls `answer_generator.generate_from_messages(...)` directly.
- `LocalModelAnswerGenerator.generate_from_messages(...)` did not call `_ensure_loaded()`.
- The native `generate(...)` path loaded the model first, so this bug only appeared on the LangChain backend path.

Fix:

- Updated `src/agents/generators.py` so `LocalModelAnswerGenerator.generate_from_messages(...)` calls `_ensure_loaded()` before accessing the tokenizer.

### Failure 2: Windows console could not print model output

Observed error:

```text
UnicodeEncodeError: 'gbk' codec can't encode character
```

Root cause:

- The local model generated Unicode content that Windows PowerShell attempted to print with `gbk`.

Fix:

- Updated `src/runtime/cli.py` to reconfigure `stdout` and `stderr` to UTF-8 when the runtime supports it.

## 4. Final Result

Final status: `PASS`

Observed behavior:

- Router selected `medicare`
- Confidence: `0.9478`
- Top-2 domains: `medicare`, `irs`
- Retrieval returned Medicare citations
- LangChain backend invoked the local model generator
- CLI printed the final response successfully

Runtime notes:

- Model checkpoint shards loaded successfully.
- `torch` emitted a `pynvml` deprecation warning.
- Transformers emitted a `torch_dtype` deprecation warning.
- Generation emitted a warning about `top_k`; it did not fail the smoke.

## 5. Claim Boundary

Verified:

- `--agent-backend langchain --response-mode local-model` can load the local model and produce a routed answer.
- The custom router remains in control while LangChain handles retrieval/prompt chain composition.
- The CLI can print Unicode local-model output on Windows after the UTF-8 fix.

Not verified:

- Full 10-case `eval-agent` quality metrics with `response-mode local-model`.
- Whether local-model answers are always sufficiently grounded.
- Whether generation parameters are optimal.
- Whether the path works on a fresh clean-room environment.
