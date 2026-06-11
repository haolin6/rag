# Short Query Contextualization Fix - 2026-05-12

## Problem

The Web demo handled explicit domain-rich questions such as:

```text
Medicare Part B late enrollment penalty 晚注册会不会有罚金？
```

but over-fell back on natural short Chinese policy questions such as:

```text
晚注册会不会有罚金？
欠税能不能分期还？
退休金最早几岁能领？
永久残疾学生贷款能不能免？
```

This was a product-level issue: real users do not usually name the agency or English policy phrase before asking.

## Root Cause

Two layers were too literal:

- Router profiles had insufficient Chinese short-query signals, so top domain confidence often stayed below `0.48`.
- Retrieval used the raw short query, so terms like `晚注册` or `分期还` did not reliably match knowledge chunks that also contain canonical English policy names.

## Fix

Added `src/runtime/query_expansion.py`.

The expansion layer maps natural short expressions to domain-specific canonical retrieval/routing hints, for example:

- `晚注册 + 罚金` -> `Medicare Part B late enrollment penalty`
- `公司保险 + 特殊注册` -> `Medicare Special Enrollment Period employer coverage`
- `欠税 + 分期/按月` -> `IRS payment plan installment agreement`
- `报税 + 延期` -> `IRS extension to file not extension to pay`
- `退休金 + 最早/几岁/领取` -> `Social Security retirement benefits age 62`
- `永久残疾 + 学生贷款/贷款/免` -> `Federal Student Aid TPD discharge`

The router uses expanded text for scoring. Domain agents use expanded text for retrieval while keeping the original user query in the response context.

## Guardrail

The fix does not map completely generic questions such as:

- `申请状态怎么查？`
- `这个罚金能不能免？`

Those still trigger clarification, because they lack enough policy or domain signal.

## Verification

New eval set:

- `data/eval/agent_dialogue_short_query_v1.jsonl`
- `data/eval/agent_dialogue_short_query_v1_schema.md`

Command:

```powershell
.venv_full_ml_cleanroom\Scripts\python.exe -m src.runtime.cli eval-agent --embedding-backend tfidf --agent-backend native --response-mode template --cases data\eval\agent_dialogue_short_query_v1.jsonl --output-path reports\agent_dialogue_short_query_v1_predictions.jsonl --metrics-out reports\agent_dialogue_short_query_v1_report.csv --details-out reports\agent_dialogue_short_query_v1_details.jsonl
```

Result:

```text
case_count: 8.0000
domain_accuracy: 1.0000
grounded_answer_rate: 1.0000
citation_support_rate: 1.0000
clarification_accuracy: 1.0000
final_task_success_rate: 1.0000
```

Regression:

- Existing router eval: passed.
- Existing agent eval: passed.
- Review-loop eval: passed.
- Web smoke after restart:
  - `晚注册会不会有罚金？` -> `domain=medicare`, `status=approved`, `citations=3`
  - `欠税能不能分期还？` -> `domain=irs`, `status=approved`, `citations=3`
  - `申请状态怎么查？` -> `clarify=True`, `citations=0`
