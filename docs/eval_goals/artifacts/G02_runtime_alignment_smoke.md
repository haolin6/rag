# G02 Runtime Alignment Smoke

Date: 2026-06-15

Goal: `G02_runtime_alignment_gate`

Result type: `smoke_only`

This artifact proves that a Doc2Dial-aligned runtime profile can be selected, can load the aligned four-domain set, and can run a minimal route/retrieval path. It is not a formal quality baseline.

## Files Added

Runtime profile:

- `configs/runtime/doc2dial_aligned.yaml`

Aligned runtime domain configs:

- `configs/domains_doc2dial_runtime/dmv.yaml`
- `configs/domains_doc2dial_runtime/ssa.yaml`
- `configs/domains_doc2dial_runtime/studentaid.yaml`
- `configs/domains_doc2dial_runtime/va.yaml`

Legacy profile and domain configs were not modified.

## Profile Manifest

```yaml
runtime_track: doc2dial_aligned_runtime
domain_set_id: doc2dial_aligned_v1
runtime_profile: configs/runtime/doc2dial_aligned.yaml
domain_config_dir: configs/domains_doc2dial_runtime
corpus_snapshot_id: doc2dial_gold_chunks_section_small_v1
embedding_backend: tfidf
response_mode: template
rerank_backend: none
claim_grounding_mode: off
result_type: smoke_only
```

## Static Load Smoke

Command:

```powershell
.venv_full_ml_cleanroom\Scripts\python.exe -c "from pathlib import Path; from src.runtime.config_loader import load_runtime_config, load_domain_specs; cfg=load_runtime_config(Path('configs/runtime/doc2dial_aligned.yaml')); specs=load_domain_specs(cfg.domain_config_dir, knowledge_variant=cfg.knowledge_variant); print(cfg.domain_config_dir); print(sorted(specs)); print(cfg.embedding_backend, cfg.response_mode, cfg.rerank_backend, cfg.grounding.high_risk_domains)"
```

Observed output:

```text
C:\Users\haolin6\Desktop\new project\configs\domains_doc2dial_runtime
['dmv', 'ssa', 'studentaid', 'va']
tfidf template none ()
```

Interpretation:

- The aligned runtime profile resolves to `configs/domains_doc2dial_runtime`.
- The aligned domain set is exactly `dmv / ssa / studentaid / va`.
- The smoke stack is GitHub-safe: TF-IDF + template + no reranker.
- Claim grounding is off for the smoke profile, and high-risk domains are empty to avoid carrying legacy `irs/medicare` risk config into the aligned smoke.

## Routed Chat Smoke

Command:

```powershell
.venv_full_ml_cleanroom\Scripts\python.exe -m src.runtime.cli chat --runtime-config configs/runtime/doc2dial_aligned.yaml --query "I need to change the address on my license and registration at the DMV." --debug
```

Observed router decision:

```json
{
  "domain": "dmv",
  "confidence": 0.934,
  "reason": "top score 0.654 vs va 0.206; matched keywords: DMV",
  "top2_domains": ["dmv", "va"],
  "raw_scores": {
    "dmv": 0.6537,
    "va": 0.2059,
    "studentaid": 0.1869,
    "ssa": 0.1293
  }
}
```

Observed response facts:

- `response.domain = dmv`
- `used_tool = retrieve_knowledge`
- `needs_clarification = false`
- `final_task_success = true`
- citations were returned from `IBM/doc2dial#...`
- top hit was `doc2dial_dmv_information-about-transaction-entries-3-0_section_small_0009`
- debug trace included `stage = retrieve`, `backend = tfidf`, `rerank=none`

Interpretation:

- The aligned profile can route a DMV query.
- The aligned profile can instantiate the DMV retriever.
- The aligned profile can read the Doc2Dial gold-section corpus.
- The aligned profile can produce a template response with citations.

This is not evidence of answer quality, grounding quality, or production readiness.

## Legacy Profile Preservation Smoke

Command:

```powershell
.venv_full_ml_cleanroom\Scripts\python.exe -c "from pathlib import Path; from src.runtime.config_loader import load_runtime_config, load_domain_specs; cfg=load_runtime_config(Path('configs/runtime/default.yaml')); specs=load_domain_specs(cfg.domain_config_dir, knowledge_variant=cfg.knowledge_variant); print(cfg.domain_config_dir); print(sorted(specs)); print(cfg.embedding_backend, cfg.response_mode, cfg.rerank_backend, cfg.grounding.high_risk_domains)"
```

Observed output:

```text
C:\Users\haolin6\Desktop\new project\configs\domains
['irs', 'medicare', 'ssa', 'studentaid']
tfidf template none ('medicare', 'irs')
```

Interpretation:

- The legacy default runtime still points to `configs/domains`.
- The legacy domain set is still `irs / medicare / ssa / studentaid`.
- The legacy high-risk domains remain `medicare / irs`.
- No legacy domain config was deleted or replaced.

## Formal Eval Rerun Boundary

After this gate, the following formal aligned results still need to be generated in later goals before they can enter the aligned main scorecard:

- Aligned router eval for `dmv/ssa/studentaid/va/fallback`.
- Aligned E2E or thin-slice runtime cases.
- Aligned review-loop smoke/eval if review-loop is part of the chain.
- Aligned report manifest and scorecard.
- Track-separated badcase inbox.

The current G02 output does not satisfy any of those formal result requirements. It only proves that aligned runtime profile selection and smoke execution are possible.

## Non-Changes

This goal did not:

- Modify `src/`.
- Modify `data/eval/`.
- Modify historical `reports/`.
- Delete `irs` or `medicare`.
- Replace `configs/runtime/default.yaml`.
- Create a formal baseline.
- Create a project scorecard.
- Promote any badcase.

