# Interview Demo Runner Report

Generated date: 2026-05-08
Python: `C:\Users\haolin6\Desktop\new project\.venv_full_ml_cleanroom\Scripts\python.exe`
Overall status: `passed`

## Purpose

This runner executes the reproducible subset of the 5-minute interview demo: one single-domain routed chat, one cross-domain fallback chat, router eval, and paraphrase-boundary eval.

It intentionally does not run heavy local-model generation or LlamaFactory training. Those remain evidence-report paths, not live-demo prerequisites.

## Required Artifact Check

| Artifact | Exists |
| --- | --- |
| `docs\project_handbook.md` | `True` |
| `docs\verification_matrix.md` | `True` |
| `reports\local_model_quality_eval_v1_2026-05-05.md` | `True` |
| `reports\interview\claim_boundary_cheat_sheet.md` | `True` |
| `reports\interview\5分钟现场演示脚本.md` | `True` |

## Metrics

### domain_router_eval

| Metric | Value |
| --- | --- |
| `case_count` | `12.0000` |
| `domain_accuracy` | `1.0000` |
| `top2_recall` | `1.0000` |
| `low_confidence_abstain_rate` | `1.0000` |
| `cross_domain_misroute_rate` | `0.0000` |

### paraphrase_boundary_eval

| Metric | Value |
| --- | --- |
| `case_count` | `16.0000` |
| `domain_accuracy` | `1.0000` |
| `grounded_answer_rate` | `1.0000` |
| `citation_support_rate` | `1.0000` |
| `clarification_accuracy` | `1.0000` |
| `final_task_success_rate` | `1.0000` |

## Step Results

### single_domain_medicare_chat

- Status: `passed`
- Return code: `0`
- Elapsed seconds: `5.22`

Command:

```powershell
"C:\Users\haolin6\Desktop\new project\.venv_full_ml_cleanroom\Scripts\python.exe" -m src.runtime.cli chat --agent-backend langchain --embedding-backend tfidf --mode routed --query "Medicare Part B 晚注册会不会罚钱？" --debug
```

Stdout:

```text
=== Router Decision ===
{
  "domain": "medicare",
  "confidence": 0.9478,
  "reason": "top score 0.576 vs irs 0.080; matched keywords: Medicare, Part B",
  "top2_domains": [
    "medicare",
    "irs"
  ],
  "raw_scores": {
    "medicare": 0.5757,
    "irs": 0.0797,
    "ssa": 0.0504,
    "studentaid": 0.0283
  }
}
=== Final Response ===
{
  "domain": "medicare",
  "answer": "按 Medicare 的公开说明，官方页面说明，Part B 常见规则是：如果本来可以投保却没有投保，并且不符合 Special Enrollment Period 等例外，通常每晚 12 个月会增加 10% penalty，并加到 Part B premium 上。 Medicare 的 Special Enrollment Period 页面说明，如果离开 employer 或 union coverage（包括 COBRA），加入 Medicare Advantage 或 Part D 的机会通常持续到 coverage 结束月份之后的 2 个完整月份。 如需最新细则，请以引用来源原文为准。",
  "citations": [
    {
      "chunk_id": "medicare_002",
      "title": "Part B late enrollment penalty 的常见计算逻辑",
      "source": "https://www.medicare.gov/basics/costs/medicare-costs/avoid-penalties",
      "score": 0.3997,
      "snippet": "官方页面说明，Part B 常见规则是：如果本来可以投保却没有投保，并且不符合 Special Enrollment Period 等例外，通常每晚 12 个月会增加 10% penalty，并加到 Part B premium 上。"
    },
    {
      "chunk_id": "medicare_003",
      "title": "Employer coverage 结束后的 Special Enrollment Period",
      "source": "https://www.medicare.gov/basics/get-started-with-medicare/get-more-coverage/joining-a-plan/special-enrollment-periods",
      "score": 0.2241,
      "snippet": "Medicare 的 Special Enrollment Period 页面说明，如果离开 employer 或 union coverage（包括 COBRA），加入 Medicare Advantage 或 Part D 的机会通常持续到 coverage 结束月份之..."
    },
    {
      "chunk_id": "medicare_001",
      "title": "Late enrollment penalties 的总体规则",
      "source": "https://www.medicare.gov/basics/costs/medicare-costs/avoid-penalties",
      "score": 0.1655,
      "snippet": "Medicare 说明，如果在 Initial Enrollment Period 该投保却没有投保，而且又没有与 Medicare 类似价值的其他 coverage，之后可能产生 late enrollment penalty。罚金会加到 monthly premium ..."
    }
  ],
  "needs_clarification": false,
  "used_tool": "retrieve_knowledge",
  "debug_trace": [
    {
      "stage": "router_handoff",
      "domain": "medicare",
      "confidence": 0.9478,
      "reason": "top score 0.576 vs irs 0.080; matched keywords: Medicare, Part B"
    },
    {
      "stage": "tool_plan",
      "agent_backend": "langchain",
      "used_tool": "retrieve_knowledge",
      "needs_clarification": false,
      "tool_note": ""
    },
    {
      "stage": "retrieval",
      "agent_backend": "langchain",
      "backend": "tfidf",
      "notes": [],
      "top_hits": [
        {
          "chunk_id": "medicare_002",
          "title": "Part B late enrollment penalty 的常见计算逻辑",
          "score": 0.3997,
          "source": "https://www.medicare.gov/basics/costs/medicare-costs/avoid-penalties"
        },
        {
          "chunk_id": "medicare_003",
          "title": "Employer coverage 结束后的 Special Enrollment Period",
          "score": 0.2241,
          "source": "https://www.medicare.gov/basics/get-started-with-medicare/get-more-coverage/joining-a-plan/special-enrollment-periods"
        },
        {
          "chunk_id": "medicare_001",
          "title": "Late enrollment penalties 的总体规则",
          "score": 0.1655,
          "source": "https://www.medicare.gov/basics/costs/medicare-costs/avoid-penalties"
        }
      ]
    }
  ],
  "final_task_success": true
}

```

### cross_domain_fallback_chat

- Status: `passed`
- Return code: `0`
- Elapsed seconds: `5.02`

Command:

```powershell
"C:\Users\haolin6\Desktop\new project\.venv_full_ml_cleanroom\Scripts\python.exe" -m src.runtime.cli chat --agent-backend langchain --embedding-backend tfidf --mode routed --query "我 65 岁准备退休，想知道该先办社保退休金还是先看 Medicare 投保。" --debug
```

Stdout:

```text
=== Router Decision ===
{
  "domain": "",
  "confidence": 0.35,
  "reason": "cross-domain relationship question: ssa mixed with medicare",
  "top2_domains": [
    "ssa",
    "medicare"
  ],
  "raw_scores": {
    "ssa": 0.35,
    "medicare": 0.35
  }
}
=== Final Response ===
{
  "domain": "fallback",
  "answer": "我暂时不能高置信度地判断你属于哪个公共服务领域。请补充你更接近 Social Security Administration 或 Medicare 中的哪一类问题，或者直接说明你关注的是学生资助、社保、税务还是 Medicare。",
  "citations": [],
  "needs_clarification": true,
  "used_tool": "ask_clarification",
  "debug_trace": [
    {
      "stage": "fallback",
      "router_decision": {
        "domain": "",
        "confidence": 0.35,
        "reason": "cross-domain relationship question: ssa mixed with medicare",
        "top2_domains": [
          "ssa",
          "medicare"
        ],
        "raw_scores": {
          "ssa": 0.35,
          "medicare": 0.35
        }
      }
    }
  ],
  "final_task_success": false
}

```

### domain_router_eval

- Status: `passed`
- Return code: `0`
- Elapsed seconds: `5.04`

Command:

```powershell
"C:\Users\haolin6\Desktop\new project\.venv_full_ml_cleanroom\Scripts\python.exe" -m src.runtime.cli eval-router --embedding-backend tfidf --output-path "C:\Users\haolin6\Desktop\new project\reports\interview_demo_router_predictions.jsonl" --metrics-out "C:\Users\haolin6\Desktop\new project\reports\interview_demo_router_report.csv" --details-out "C:\Users\haolin6\Desktop\new project\reports\interview_demo_router_details.jsonl"
```

Stdout:

```text
Domain router evaluation finished.
case_count: 12.0000
domain_accuracy: 1.0000
top2_recall: 1.0000
low_confidence_abstain_rate: 1.0000
cross_domain_misroute_rate: 0.0000

```

### paraphrase_boundary_eval

- Status: `passed`
- Return code: `0`
- Elapsed seconds: `5.18`

Command:

```powershell
"C:\Users\haolin6\Desktop\new project\.venv_full_ml_cleanroom\Scripts\python.exe" -m src.runtime.cli eval-agent --agent-backend langchain --embedding-backend tfidf --cases "C:\Users\haolin6\Desktop\new project\data\eval\agent_dialogue_boundary_paraphrase_v1.jsonl" --output-path "C:\Users\haolin6\Desktop\new project\reports\interview_demo_boundary_paraphrase_predictions.jsonl" --metrics-out "C:\Users\haolin6\Desktop\new project\reports\interview_demo_boundary_paraphrase_report.csv" --details-out "C:\Users\haolin6\Desktop\new project\reports\interview_demo_boundary_paraphrase_details.jsonl"
```

Stdout:

```text
Agent dialogue evaluation finished.
case_count: 16.0000
domain_accuracy: 1.0000
grounded_answer_rate: 1.0000
citation_support_rate: 1.0000
clarification_accuracy: 1.0000
final_task_success_rate: 1.0000

```
