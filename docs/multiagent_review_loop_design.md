# Multi-Agent Review Loop Design

## Why This Exists

The routed-agent demo already had routing, retrieval, tool policy, fallback, and citations. The main gap was that the system still behaved like a single draft generator with trace output. The review loop adds an explicit second pass so bad drafts can be rejected or rewritten before being shown as final.

This is intentionally a constrained multi-agent loop, not a production autonomous platform.

## Runtime Flow

```text
User Query
  -> Domain Router
  -> Domain Agent + RAG / Tool Policy
  -> Draft Answer
  -> Evidence Researcher
  -> Citation Verifier
  -> Risk Reviewer
  -> Coordinator
  -> Final Answer
```

## Reviewer Roles

| Reviewer | Responsibility | Current implementation |
| --- | --- | --- |
| Evidence Researcher | Checks whether the draft has citations or a valid tool/clarification boundary. | Deterministic reviewer |
| Citation Verifier | Flags unsupported, overconfident, or citation-conflicting claims. | Deterministic reviewer |
| Risk Reviewer | Flags fallback, clarification, and low-confidence routing cases. | Deterministic reviewer |
| Coordinator | Approves, asks for clarification, or replaces unsafe drafts. | Deterministic coordinator |

## Override Behavior

The coordinator replaces the draft when either condition is true:

- A policy answer has no citation or valid tool boundary.
- The answer contains an overconfident or citation-conflicting claim.

The replacement answer does not pretend to know the policy result. It asks for more evidence or a narrower query, which keeps the final response within the evidence boundary.

## Acceptance Criteria

- CLI can run review mode:

```powershell
.venv_full_ml_cleanroom\Scripts\python.exe -m src.runtime.cli chat --review-loop --embedding-backend tfidf --agent-backend native --response-mode template --query "Medicare Part B late enrollment penalty 晚注册会不会有罚金？"
```

- Review eval passes all expectations:

```powershell
.venv_full_ml_cleanroom\Scripts\python.exe -m src.runtime.cli eval-review --embedding-backend tfidf --agent-backend native --response-mode template
```

- Required report targets:
  - `reports/multiagent_review_v1_report.csv`
  - `reports/multiagent_review_v1_details.jsonl`
  - `reports/multiagent_review_v1_predictions.jsonl`

## Current Boundary

This loop demonstrates inspectable reviewer collaboration and override behavior. It is not yet a production supervisor with live policy search, human escalation queues, security review, or API-model arbitration.
