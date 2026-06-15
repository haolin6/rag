# G01 Domain Boundary Report

Date: 2026-06-15

Goal: `G01_inventory_boundary_freeze`

This report freezes the domain-boundary decision before runtime alignment work starts.

## Current Runtime Boundary

Current default runtime profile:

```yaml
path: configs/runtime/default.yaml
domain_config_dir: configs/domains
embedding_backend: tfidf
agent_backend: native
response_mode: template
grounding.high_risk_domains:
  - medicare
  - irs
```

Current runtime domain config directory:

```text
configs/domains/
  irs.yaml
  medicare.yaml
  ssa.yaml
  studentaid.yaml
```

This is the `legacy_curated_runtime` track. It supports the public-service routed-agent demo, but it is not aligned with the Doc2Dial gold four-domain set.

## Target Aligned Boundary

Target formal eval/runtime domain set:

```yaml
track: doc2dial_aligned_runtime
domain_set_id: doc2dial_aligned_v1
domains:
  - dmv
  - ssa
  - studentaid
  - va
```

Existing Doc2Dial gold config directory:

```text
configs/domains_doc2dial_gold/
  dmv.yaml
  ssa.yaml
  studentaid.yaml
  va.yaml
```

These files currently point to:

```text
data/knowledge/doc2dial_gold/<domain>/chunks_section_small_v1.jsonl
```

They are retrieval-eval configs, not complete runtime agent configs. Static inspection showed they have Doc2Dial knowledge paths and `allowed_tools: retrieve_knowledge`, but `system_prompt_template` is empty and the files do not provide the same full routing metadata/clarification policies as `configs/domains/*.yaml`.

## Why Runtime Alignment Is Required Before Formal Scorecard

The current runtime and the target gold dataset only overlap on:

```text
ssa
studentaid
```

Mismatch:

```text
legacy only: irs, medicare
aligned only: dmv, va
```

Changing the runtime domain set affects:

- Router label space.
- Domain config path.
- Retrieval corpus/index snapshot.
- Expected domain distribution.
- Review/grounding high-risk settings.
- E2E citations and fallback behavior.
- Badcase owner-layer routing.

Therefore, any runtime-sensitive result generated before G02 must be marked as `legacy_runtime_result`, `smoke_only`, or `unknown_until_verified`. It cannot be promoted into the aligned main scorecard.

## Two-Track Policy

| Track | Domain set | Allowed use | Forbidden use |
| --- | --- | --- | --- |
| `legacy_curated_runtime` | `studentaid/ssa/irs/medicare` | GitHub demo, historical comparison, migration smoke, interview demo with boundary | Aligned formal baseline, aligned scorecard, Doc2Dial gold-domain claim |
| `doc2dial_aligned_runtime` | `dmv/ssa/studentaid/va` | Main formal eval, retrieval/generation/router/E2E consistency, future badcase loop | Claiming current legacy reports as aligned without rerun/remap |
| `studentaid_single_domain_generation` | `studentaid` | SFT/DPO/generation explanation, preference boundary, tool-policy sub-evidence | Claiming four-domain training coverage |
| `doc2dial_gold_retrieval_offline` | `dmv/ssa/studentaid/va` | Retrieval/rerank gold-span scorecard component | Answer-generation quality claim |

## Required G02 Migration Checks

G02 must resolve or explicitly document these items:

1. Runtime profile:
   - Add or select an aligned runtime profile.
   - Record `domain_set_id: doc2dial_aligned_v1`.
   - Ensure aligned profile does not overwrite the legacy profile.

2. Domain config directory:
   - Do not blindly reuse `configs/domains_doc2dial_gold` as full runtime config.
   - Either create a runtime-complete aligned config directory, or add missing runtime metadata in a controlled way.

3. Minimal runtime fields for `dmv/ssa/studentaid/va`:
   - `domain_id`
   - `display_name`
   - `description`
   - `knowledge_source_paths`
   - `retrieval_top_k`
   - `allowed_tools`
   - `routing_keywords`
   - `routing_examples`
   - `domain_boundary_hints`
   - `clarification_policy`
   - `system_prompt_template`

4. Corpus snapshot:
   - Aligned runtime should use the Doc2Dial gold corpus snapshot or explicitly declare a compatible corpus snapshot.
   - Main G02 smoke should not mix curated `irs/medicare` chunks with Doc2Dial `dmv/va`.

5. Review/grounding risk:
   - Current default high-risk domains are `medicare/irs`.
   - For aligned runtime, risk policy must be either domain-agnostic or explicitly adapted to `dmv/ssa/studentaid/va`.

6. Report namespace:
   - All G02 smoke artifacts must be named as smoke.
   - No G02 output may be called a formal baseline.

## G01 Decisions

Decisions frozen by this goal:

- Main formal domain set is `dmv/ssa/studentaid/va`.
- Current GitHub demo domain set remains `studentaid/ssa/irs/medicare`.
- Legacy configs and reports are not deleted.
- `irs/medicare` are not Doc2Dial gold domains.
- Runtime-sensitive formal results must wait until after G02.
- Static design assets can be created before runtime alignment.
- Badcase pools must not merge failures across legacy and aligned tracks.

## G01 Non-Changes

This goal did not:

- Modify `src/`.
- Modify `configs/`.
- Modify `data/eval/`.
- Modify `reports/`.
- Run a runtime quality eval.
- Create a new dataset.
- Create an aligned baseline.

