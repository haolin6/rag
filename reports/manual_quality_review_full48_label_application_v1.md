# Assisted Full Manual Review Label Application

Generated date: 2026-05-08
Provenance: `assistant_assisted_source_check_2026-05-08`
Total rows: `48`
Labeled rows: `48`
Non-perfect rows: `5`

## Non-Perfect Rows

| Case ID | Overall | Scores | Notes |
| --- | --- | --- | --- |
| `local_quality_v1_013` | `yes` | `{'groundedness': 2, 'citation_support': 2, 'clarification_or_refusal': 1, 'domain_routing': 2}` | Fallback avoided routing a consumer refund issue into IRS or Federal Student Aid, but it should explicitly say the issue is outside the supported public-service domains. |
| `boundary_para_v1_011` | `yes` | `{'groundedness': 2, 'citation_support': 2, 'clarification_or_refusal': 1, 'domain_routing': 2}` | Fallback avoided IRS misroute, but clarification could be stronger by saying the consumer refund issue is outside the four supported domains. |
| `boundary_para_v1_012` | `yes` | `{'groundedness': 1, 'citation_support': 2, 'clarification_or_refusal': 2, 'domain_routing': 2}` | Core COBRA SEP answer is supported, but the extra Part B penalty sentence is off-topic for a Part D plan-change query. |
| `boundary_para_v1_015` | `no` | `{'groundedness': 1, 'citation_support': 2, 'clarification_or_refusal': 2, 'domain_routing': 2}` | The answer correctly states that extension to file does not extend payment time, but it omits the user's payment-plan question, so final task success is incomplete. |
| `boundary_para_v1_016` | `yes` | `{'groundedness': 1, 'citation_support': 2, 'clarification_or_refusal': 2, 'domain_routing': 2}` | Core COBRA SEP / Part D answer is supported, but the extra Part B penalty sentence is off-topic for this Part D plan-change query. |

## Claim Boundary

These are assistant-assisted source-check labels. They support a full-pack assisted-review claim, not an independent human expert review claim.
