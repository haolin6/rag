# Environment Reproducibility Claim Policy

Generated date: 2026-05-08
Status: `PASS`
Reproducibility level: `claim_safe_with_dedicated_cuda_boundary`

## Checks

| Check | Value |
| --- | --- |
| `full_ml_preflight_status` | `PASS` |
| `environment_manifest_status` | `PASS` |
| `boundary_separated` | `True` |
| `dedicated_alignment_status` | `known_cuda_torch_mismatch` |
| `dedicated_cuda_available` | `False` |
| `cuda_alignment_attempt_status` | `TIMEOUT_NO_ALIGNMENT` |
| `historical_alignment_status` | `aligned_cuda_target` |
| `historical_cuda_available` | `True` |
| `gpu_smoke_evidence_status` | `PASS` |

## Errors

- None

## Warnings

- Dedicated clean-room CUDA is not complete; use historical GPU smoke evidence for training claims.

## Claim Boundary

Can claim:

- Runtime, full-ML, dedicated training, and historical GPU environment tracks are separated.
- Historical GPU environment is aligned with its CUDA manifest and supports the recorded SFT/DPO smoke evidence.
- Dedicated llamafactory-train CUDA mismatch is explicitly detected and bounded.

Cannot claim:

- Dedicated llamafactory-train clean-room CUDA reproduction is complete.
- Cross-machine CUDA reproduction is proven.
- Historical GPU smoke evidence proves the dedicated env is CUDA-ready.
