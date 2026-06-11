# Boundary Paraphrase Eval v1 2026-05-05

## 1. Purpose

This report validates the third routed-agent boundary batch.

Unlike the earlier `agent_dialogue_boundary_v1`, this batch focuses on more natural and noisy user wording:

- colloquial Chinese
- English/Chinese mixed terms
- typos and shorthand
- relationship-style cross-domain questions
- misleading public-service keywords in unrelated consumer-support questions

## 2. Dataset

- Cases: `data/eval/agent_dialogue_boundary_paraphrase_v1.jsonl`
- Schema: `data/eval/agent_dialogue_boundary_paraphrase_v1_schema.md`
- Case count: `16`

Coverage:

| Type | Examples | Expected Behavior |
| --- | --- | --- |
| Colloquial cross-domain relation | `SSA 钱和 Medicare B 罚款先办哪个` | fallback / clarification |
| Mixed English/Chinese relation | `IRS payment plan 会让 Medicare premium 变贵吗` | fallback / clarification |
| StudentAid / IRS boundary | `ITIN 顶替 FAFSA eligible noncitizen` | fallback / clarification |
| Unsupported subtopic | `Medigap 海外急诊` | fallback / clarification |
| Misleading unrelated keyword | `支付宝退款但商家不理，这属于 IRS 吗` | fallback / clarification |
| Single-domain noisy query | `madicare Part D，COBRA 结束还能改 plan 吗` | Medicare answer with citation |

## 3. First Run

Command:

```powershell
.venv_full_ml_cleanroom\Scripts\python.exe -m src.runtime.cli eval-agent --agent-backend langchain --embedding-backend tfidf --cases data\eval\agent_dialogue_boundary_paraphrase_v1.jsonl --output-path reports\agent_dialogue_boundary_paraphrase_v1_predictions.jsonl --metrics-out reports\agent_dialogue_boundary_paraphrase_v1_report.csv --details-out reports\agent_dialogue_boundary_paraphrase_v1_details.jsonl
```

Initial metrics:

| Metric | Value |
| --- | --- |
| `case_count` | `16.0000` |
| `domain_accuracy` | `0.6250` |
| `grounded_answer_rate` | `1.0000` |
| `citation_support_rate` | `1.0000` |
| `clarification_accuracy` | `0.6250` |
| `final_task_success_rate` | `0.6250` |

Initial failures:

| Case | Expected | Initial Actual | Root Cause |
| --- | --- | --- | --- |
| `boundary_para_v1_001` | fallback | Medicare | `先办哪个` was not treated as a cross-domain relationship marker |
| `boundary_para_v1_003` | fallback | StudentAid | `顶替 FAFSA` was not treated as StudentAid/IRS relationship ambiguity |
| `boundary_para_v1_004` | fallback | IRS | `会让 Medicare premium` was not treated as IRS/Medicare relationship ambiguity |
| `boundary_para_v1_005` | fallback | Medicare | `是不是 Part B 就不会罚` was not treated as SSA/Medicare relationship ambiguity |
| `boundary_para_v1_011` | fallback | IRS | Consumer refund wording with misleading `IRS` keyword was not filtered |
| `boundary_para_v1_014` | fallback | Medicare | `Medigap` overseas emergency is outside the teaching knowledge base |

## 4. Fixes

Updated `src/runtime/router.py`:

- Added colloquial relationship markers: `顶替`, `会让`, `是不是`, `先办`, `先弄`, `先搞`, `先看`, `哪个先`, `一个系统`.
- Added consumer-refund fallback detector for `支付宝 / 商家 / 商品 / 订单 / 发货` style questions.
- Added unsupported `Medigap + overseas/travel/emergency` fallback detector.
- Added a precise StudentAid TPD qualification exception so valid questions about `VA / SSA disability / doctor` TPD qualification paths still route to StudentAid.

## 5. Final Results

Final metrics:

| Metric | Value |
| --- | --- |
| `case_count` | `16.0000` |
| `domain_accuracy` | `1.0000` |
| `grounded_answer_rate` | `1.0000` |
| `citation_support_rate` | `1.0000` |
| `clarification_accuracy` | `1.0000` |
| `final_task_success_rate` | `1.0000` |

Artifacts:

- `reports/agent_dialogue_boundary_paraphrase_v1_predictions.jsonl`
- `reports/agent_dialogue_boundary_paraphrase_v1_report.csv`
- `reports/agent_dialogue_boundary_paraphrase_v1_details.jsonl`

## 6. Regression Checks

After the router fix, the following regressions also passed:

| Eval | Cases | Result |
| --- | --- | --- |
| `domain_router_eval_v1` | 12 | all tracked metrics `1.0000` |
| `agent_dialogue_boundary_v1` | 14 | all tracked metrics `1.0000` |
| `agent_dialogue_local_model_quality_v1` template | 32 | all tracked metrics `1.0000` |
| `agent_dialogue_local_model_quality_v1` local-model | 32 | all tracked structural metrics `1.0000` |
| local-model quality audit | 32 | `quality_gate_pass = 1.0000` |

## 7. Claim Boundary

Verified:

- The routed-agent now handles a third batch of noisier boundary paraphrases.
- The fix did not regress the original boundary eval, router eval, or local-model quality eval.
- The new rules are still lightweight runtime routing rules, not a trained semantic router.

Not verified:

- Arbitrary user paraphrases outside the curated eval sets.
- Production-grade policy triage across complete public-service corpora.
- Human-reviewed ambiguity policy quality.

## 8. Interview Takeaway

The strongest explanation:

> I added a third boundary batch with more natural user language. It initially failed 6 of 16 cases, mostly because colloquial relationship phrases like “先办哪个” and misleading keywords like “支付宝退款但 IRS” were not covered. I then made a minimal router fix, added explicit unsupported-topic handling for Medigap travel, and reran old and new evals to make sure the fix improved robustness without regressing prior evidence.
