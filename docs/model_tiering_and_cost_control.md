# Model Tiering and Cost Control

## Default Decision

No online training of a large model is required for the current stage.

The project is still limited by product shape, evaluation coverage, and evidence-bound orchestration. Training a larger model before these gates pass would mostly add cost and make claims harder to defend.

## Current Tiers

| Layer | Default | Optional upgrade | Upgrade gate |
| --- | --- | --- | --- |
| Domain routing | TF-IDF / keyword-scored router | local sentence-transformers embedding | Router misses repeat on boundary eval |
| Retrieval | TF-IDF char-ngram RAG | local dense embeddings | Citation recall becomes the bottleneck |
| Domain answer | template generator | local HF causal LM | Template output is too rigid after retrieval is correct |
| Review agents | deterministic small reviewers | stronger API model for verifier/coordinator | Review eval shows deterministic false positives/negatives |
| Training | none for this loop | SFT/DPO on a narrow failure class | Eval failures are stable, labeled, and not fixable by routing/RAG |

## Recommended Next Model Choice

Keep the default as deterministic reviewers plus template response generation. If a stronger model is needed later, add it only to the `citation_verifier` or `coordinator` backend first. Those roles have compact prompts, clear eval labels, and lower cost than replacing the whole domain agent.

## When Training Becomes Justified

Only consider new SFT/DPO when all are true:

- The same failure type appears across multiple held-out cases.
- The failure is not solved by better retrieval, clearer tool policy, or prompt/schema constraints.
- There is a labeled eval slice that can show improvement after training.
- The trained model can be compared against the deterministic or template baseline.

## Interview Claim Boundary

Safe wording:

> I did not jump to online large-model training. I first made the agent loop inspectable, added reviewer override behavior, and used eval gates to decide whether a stronger model is justified.

Unsafe wording:

> This project already has a production multi-agent large-model training platform.
