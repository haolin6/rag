# LangChain Local-Model Gate

Generated date: 2026-05-08
Status: `PASS`

## Bundles

| Bundle | Cases | Predictions | Details | Status | Strict Quality |
| --- | --- | --- | --- | --- | --- |
| `agent_dialogue_eval_v1_langchain_local_model` | `10` | `10` | `10` | `PASS` | `False` |
| `agent_dialogue_local_model_quality_v1_langchain_local_model` | `32` | `32` | `32` | `PASS` | `True` |

## Command Reports

| Report | Status |
| --- | --- |
| `reports\langchain_local_model_smoke_2026-05-05.md` | `PASS` |
| `reports\langchain_local_model_full_eval_2026-05-05.md` | `PASS` |

## Manual Review Link

- Manual pack: `reports\manual_quality_review_pack_v1.csv`
- Linked rows: `32` / `48`
- Status: `PASS`

## Errors

- None

## Warnings

- agent_dialogue_eval_v1_langchain_local_model: generic intro answers found; treat this bundle as path smoke only: ['agent_v1_001', 'agent_v1_002', 'agent_v1_006', 'agent_v1_007']

## Claim Boundary

Can claim:

- LangChain backend can invoke local-model response generation on recorded eval paths
- 32-case local-model quality eval artifact passes current automated metrics
- manual review pack is linked to the 32-case LangChain local-model predictions

Cannot claim:

- large-scale local-model answer quality is proven
- full 48-row independent human review is complete
- fresh clean-room local-model CUDA install is proven
