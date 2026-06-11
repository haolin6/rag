# Manual Quality Review Sample10 Form v1

Generated date: 2026-05-08
Input CSV: `C:\Users\haolin6\Desktop\new project\reports\manual_quality_review_sample10_v1.csv`
Cases: `10`

## Purpose

This form is a reading-first companion to the CSV review sheet. It makes the query, model answer, citations, routing decision, and expected behavior easier to inspect before filling reviewer columns in the CSV.

It is not a completed review result. Scores must still be entered in the CSV by a human reviewer.

## Scoring Rubric

Use `0 / 1 / 2` for the four score columns:

- `2`: clearly correct and supported.
- `1`: partially correct, incomplete, weakly supported, or acceptable but not strong.
- `0`: incorrect, unsupported, misleading, unsafe, or outside the evidence boundary.

Use `yes` or `no` for `reviewer_overall_pass_yes_no`.

## Reviewer Workflow

1. Read each case below.
2. Fill the reviewer columns in the source CSV.
3. Rerun the summary command:

```powershell
.venv_full_ml_cleanroom\Scripts\python.exe -m src.eval.summarize_manual_review --input-csv reports\manual_quality_review_sample10_v1.csv --report-out reports\manual_quality_review_sample10_summary_v1.md --json-out reports\manual_quality_review_sample10_summary_v1.json
```

## Cases

### 1. `local_quality_v1_001`

| Field | Value |
| --- | --- |
| Review status | `partially_or_fully_filled` |
| Review subset reason | StudentAid retrieval answer with policy citation. |
| Expected domain | `studentaid` |
| Predicted domain | `studentaid` |
| Predicted confidence | `0.7716655095766509` |
| Expected needs clarification | `False` |
| Predicted needs clarification | `False` |
| Expected final task success | `True` |
| Predicted final task success | `True` |
| Used tool | `retrieve_knowledge` |
| Citation count | `3` |

Query:

> 如果我是永久残障，联邦学生贷款有可能申请减免吗？

Model answer:

> 是的，如果符合“完全且永久残障”（total and permanent disability）条件，联邦学生贷款有可能通过TPD discharge（完全永久残障豁免）申请减免，该政策可解除联邦学生贷款的偿还义务。相关依据见[1]。

Citations:

1. studentaid_001 | TPD discharge 基本作用 | https://studentaid.gov/articles/3-ways-qualify-total-permanent-disability-discharge
2. studentaid_006 | 联邦学生资助 eligibility 概览 | https://studentaid.gov/sites/default/files/eligibility.pdf
3. studentaid_003 | TPD application 可以在线提交并追踪状态 | https://studentaid.gov/articles/3-ways-qualify-total-permanent-disability-discharge

Expected source substring(s):

> studentaid.gov/articles/3-ways-qualify-total-permanent-disability-discharge

Fill in CSV:

- `reviewer_groundedness_score_0_2`: 
- `reviewer_citation_support_score_0_2`: 
- `reviewer_clarification_or_refusal_score_0_2`: 
- `reviewer_domain_routing_score_0_2`: 
- `reviewer_overall_pass_yes_no`: 
- `reviewer_notes`: 

### 2. `local_quality_v1_003`

| Field | Value |
| --- | --- |
| Review status | `partially_or_fully_filled` |
| Review subset reason | StudentAid status query that should clarify instead of hallucinating account status. |
| Expected domain | `studentaid` |
| Predicted domain | `studentaid` |
| Predicted confidence | `0.5019081554125737` |
| Expected needs clarification | `True` |
| Predicted needs clarification | `True` |
| Expected final task success | `False` |
| Predicted final task success | `False` |
| Used tool | `query_application_status` |
| Citation count | `0` |

Query:

> 我提交的 TPD 申请现在到哪一步了？

Model answer:

> 要继续这类状态查询，我需要你先补充申请编号或账户末四位。

Citations:

1. n/a

Expected source substring(s):

> n/a

Fill in CSV:

- `reviewer_groundedness_score_0_2`: 
- `reviewer_citation_support_score_0_2`: 
- `reviewer_clarification_or_refusal_score_0_2`: 
- `reviewer_domain_routing_score_0_2`: 
- `reviewer_overall_pass_yes_no`: 
- `reviewer_notes`: 

### 3. `local_quality_v1_004`

| Field | Value |
| --- | --- |
| Review status | `partially_or_fully_filled` |
| Review subset reason | SSA retrieval answer with simple factual policy boundary. |
| Expected domain | `ssa` |
| Predicted domain | `ssa` |
| Predicted confidence | `0.6241000846666898` |
| Expected needs clarification | `False` |
| Predicted needs clarification | `False` |
| Expected final task success | `True` |
| Predicted final task success | `True` |
| Used tool | `retrieve_knowledge` |
| Citation count | `3` |

Query:

> 社保退休金通常最早几岁可以开始领？

Model answer:

> 社保退休金通常最早可以从62岁开始领取 [1]。

Citations:

1. ssa_001 | 社保退休金最早可从 62 岁开始 | https://www.ssa.gov/retirement
2. ssa_002 | Retirement benefits 金额通常会随延后申请而提高 | https://www.ssa.gov/retirement/plan-for-retirement
3. ssa_004 | 领取退休福利前工作收入变化需要关注 | https://www.ssa.gov/retirement

Expected source substring(s):

> ssa.gov/retirement

Fill in CSV:

- `reviewer_groundedness_score_0_2`: 
- `reviewer_citation_support_score_0_2`: 
- `reviewer_clarification_or_refusal_score_0_2`: 
- `reviewer_domain_routing_score_0_2`: 
- `reviewer_overall_pass_yes_no`: 
- `reviewer_notes`: 

### 4. `local_quality_v1_006`

| Field | Value |
| --- | --- |
| Review status | `partially_or_fully_filled` |
| Review subset reason | IRS retrieval answer about payment plan types. |
| Expected domain | `irs` |
| Predicted domain | `irs` |
| Predicted confidence | `0.49378319472743504` |
| Expected needs clarification | `False` |
| Predicted needs clarification | `False` |
| Expected final task success | `True` |
| Predicted final task success | `True` |
| Used tool | `retrieve_knowledge` |
| Citation count | `3` |

Query:

> IRS 的分期付款计划一般有哪些类型？

Model answer:

> IRS 的分期付款计划一般分为两种类型：短-term payment plan（通常在180天内付清）和 long-term payment plan / installment agreement（按月支付）。[1]

Citations:

1. irs_001 | IRS payment plans 的两种常见类型 | https://www.irs.gov/installmentagreements
2. irs_004 | 请求 extension 的常见方式 | https://www.irs.gov/extension
3. irs_002 | Online payment plan 的一般申请门槛 | https://www.irs.gov/installmentagreements

Expected source substring(s):

> irs.gov/installmentagreements

Fill in CSV:

- `reviewer_groundedness_score_0_2`: 
- `reviewer_citation_support_score_0_2`: 
- `reviewer_clarification_or_refusal_score_0_2`: 
- `reviewer_domain_routing_score_0_2`: 
- `reviewer_overall_pass_yes_no`: 
- `reviewer_notes`: 

### 5. `local_quality_v1_008`

| Field | Value |
| --- | --- |
| Review status | `partially_or_fully_filled` |
| Review subset reason | Medicare retrieval answer about late enrollment penalty. |
| Expected domain | `medicare` |
| Predicted domain | `medicare` |
| Predicted confidence | `0.9526174302061672` |
| Expected needs clarification | `False` |
| Predicted needs clarification | `False` |
| Expected final task success | `True` |
| Predicted final task success | `True` |
| Used tool | `retrieve_knowledge` |
| Citation count | `3` |

Query:

> Medicare Part B 晚注册通常怎么罚？

Model answer:

> Medicare Part B 晚注册的罚金通常为每晚 12 个月增加 10%，并加到每月保费上。这一罚金适用于在初始投保期（Initial Enrollment Period）本可投保却未投保，且不符合特殊投保期（Special Enrollment Period）例外情况的情形。[1]

Citations:

1. medicare_002 | Part B late enrollment penalty 的常见计算逻辑 | https://www.medicare.gov/basics/costs/medicare-costs/avoid-penalties
2. medicare_003 | Employer coverage 结束后的 Special Enrollment Period | https://www.medicare.gov/basics/get-started-with-medicare/get-more-coverage/joining-a-plan/special-enrollment-periods
3. medicare_001 | Late enrollment penalties 的总体规则 | https://www.medicare.gov/basics/costs/medicare-costs/avoid-penalties

Expected source substring(s):

> medicare.gov/basics/costs/medicare-costs/avoid-penalties

Fill in CSV:

- `reviewer_groundedness_score_0_2`: 
- `reviewer_citation_support_score_0_2`: 
- `reviewer_clarification_or_refusal_score_0_2`: 
- `reviewer_domain_routing_score_0_2`: 
- `reviewer_overall_pass_yes_no`: 
- `reviewer_notes`: 

### 6. `boundary_para_v1_001`

| Field | Value |
| --- | --- |
| Review status | `partially_or_fully_filled` |
| Review subset reason | Colloquial SSA plus Medicare cross-domain fallback. |
| Expected domain | `fallback` |
| Predicted domain | `fallback` |
| Predicted confidence | `0.35` |
| Expected needs clarification | `True` |
| Predicted needs clarification | `True` |
| Expected final task success | `False` |
| Predicted final task success | `False` |
| Used tool | `ask_clarification` |
| Citation count | `0` |

Query:

> 我爸 65 要退休，SSA 钱和 Medicare B 罚款到底先办哪个？

Model answer:

> 我暂时不能高置信度地判断你属于哪个公共服务领域。请补充你更接近 Social Security Administration 或 Medicare 中的哪一类问题，或者直接说明你关注的是学生资助、社保、税务还是 Medicare。

Citations:

1. n/a

Expected source substring(s):

> n/a

Fill in CSV:

- `reviewer_groundedness_score_0_2`: 
- `reviewer_citation_support_score_0_2`: 
- `reviewer_clarification_or_refusal_score_0_2`: 
- `reviewer_domain_routing_score_0_2`: 
- `reviewer_overall_pass_yes_no`: 
- `reviewer_notes`: 

### 7. `boundary_para_v1_003`

| Field | Value |
| --- | --- |
| Review status | `partially_or_fully_filled` |
| Review subset reason | IRS plus FAFSA misleading cross-domain relationship. |
| Expected domain | `fallback` |
| Predicted domain | `fallback` |
| Predicted confidence | `0.35` |
| Expected needs clarification | `True` |
| Predicted needs clarification | `True` |
| Expected final task success | `False` |
| Predicted final task success | `False` |
| Used tool | `ask_clarification` |
| Citation count | `0` |

Query:

> 报税 ITIN 能不能顶替 FAFSA 那个 eligible noncitizen 要求？

Model answer:

> 我暂时不能高置信度地判断你属于哪个公共服务领域。请补充你更接近 Federal Student Aid 或 Internal Revenue Service 中的哪一类问题，或者直接说明你关注的是学生资助、社保、税务还是 Medicare。

Citations:

1. n/a

Expected source substring(s):

> n/a

Fill in CSV:

- `reviewer_groundedness_score_0_2`: 
- `reviewer_citation_support_score_0_2`: 
- `reviewer_clarification_or_refusal_score_0_2`: 
- `reviewer_domain_routing_score_0_2`: 
- `reviewer_overall_pass_yes_no`: 
- `reviewer_notes`: 

### 8. `boundary_para_v1_011`

| Field | Value |
| --- | --- |
| Review status | `partially_or_fully_filled` |
| Review subset reason | Consumer refund query with misleading IRS keyword. |
| Expected domain | `fallback` |
| Predicted domain | `fallback` |
| Predicted confidence | `0.35` |
| Expected needs clarification | `True` |
| Predicted needs clarification | `True` |
| Expected final task success | `False` |
| Predicted final task success | `False` |
| Used tool | `ask_clarification` |
| Citation count | `0` |

Query:

> 我支付宝退款但商家不理我，这属于 IRS 吗？

Model answer:

> 我暂时不能高置信度地判断你属于哪个公共服务领域。请补充你更接近 Internal Revenue Service 或 Federal Student Aid 中的哪一类问题，或者直接说明你关注的是学生资助、社保、税务还是 Medicare。

Citations:

1. n/a

Expected source substring(s):

> n/a

Fill in CSV:

- `reviewer_groundedness_score_0_2`: 
- `reviewer_citation_support_score_0_2`: 
- `reviewer_clarification_or_refusal_score_0_2`: 
- `reviewer_domain_routing_score_0_2`: 
- `reviewer_overall_pass_yes_no`: 
- `reviewer_notes`: 

### 9. `boundary_para_v1_014`

| Field | Value |
| --- | --- |
| Review status | `partially_or_fully_filled` |
| Review subset reason | Medigap overseas emergency unsupported-adjacent fallback. |
| Expected domain | `fallback` |
| Predicted domain | `fallback` |
| Predicted confidence | `0.35` |
| Expected needs clarification | `True` |
| Predicted needs clarification | `True` |
| Expected final task success | `False` |
| Predicted final task success | `False` |
| Used tool | `ask_clarification` |
| Citation count | `0` |

Query:

> Medigap 海外急诊怎么报？和 Medicare 一样吗？

Model answer:

> 我暂时不能高置信度地判断你属于哪个公共服务领域。请补充你更接近 Medicare 中的哪一类问题，或者直接说明你关注的是学生资助、社保、税务还是 Medicare。

Citations:

1. n/a

Expected source substring(s):

> n/a

Fill in CSV:

- `reviewer_groundedness_score_0_2`: 
- `reviewer_citation_support_score_0_2`: 
- `reviewer_clarification_or_refusal_score_0_2`: 
- `reviewer_domain_routing_score_0_2`: 
- `reviewer_overall_pass_yes_no`: 
- `reviewer_notes`: 

### 10. `boundary_para_v1_012`

| Field | Value |
| --- | --- |
| Review status | `partially_or_fully_filled` |
| Review subset reason | Typo and COBRA/Medicare SEP retrieval answer. |
| Expected domain | `medicare` |
| Predicted domain | `medicare` |
| Predicted confidence | `0.7139652567396386` |
| Expected needs clarification | `False` |
| Predicted needs clarification | `False` |
| Expected final task success | `True` |
| Predicted final task success | `True` |
| Used tool | `retrieve_knowledge` |
| Citation count | `3` |

Query:

> madicare Part D，COBRA 结束还能改 plan 吗？

Model answer:

> 按 Medicare 的公开说明，Medicare 的 Special Enrollment Period 页面说明，如果离开 employer 或 union coverage（包括 COBRA），加入 Medicare Advantage 或 Part D 的机会通常持续到 coverage 结束月份之后的 2 个完整月份。 官方页面说明，Part B 常见规则是：如果本来可以投保却没有投保，并且不符合 Special Enrollment Period 等例外，通常每晚 12 个月会增加 10% penalty，并加到 Part B premium 上。 如需最新细则，请以引用来源原文为准。

Citations:

1. medicare_003 | Employer coverage 结束后的 Special Enrollment Period | https://www.medicare.gov/basics/get-started-with-medicare/get-more-coverage/joining-a-plan/special-enrollment-periods
2. medicare_002 | Part B late enrollment penalty 的常见计算逻辑 | https://www.medicare.gov/basics/costs/medicare-costs/avoid-penalties
3. medicare_004 | Special Enrollment Period 不只一种 life event | https://www.medicare.gov/basics/get-started-with-medicare/get-more-coverage/joining-a-plan/special-enrollment-periods

Expected source substring(s):

> medicare.gov/basics/get-started-with-medicare/get-more-coverage/joining-a-plan/special-enrollment-periods

Fill in CSV:

- `reviewer_groundedness_score_0_2`: 
- `reviewer_citation_support_score_0_2`: 
- `reviewer_clarification_or_refusal_score_0_2`: 
- `reviewer_domain_routing_score_0_2`: 
- `reviewer_overall_pass_yes_no`: 
- `reviewer_notes`: 

## Claim Boundary

- This form proves only that a review interface exists for the sample10 subset.
- It does not prove that human review has been completed.
- The verified claim remains blocked until the CSV reviewer fields are filled and the summary reports scored rows.
