# LlamaFactory GPU Smoke Evidence Gate

Generated date: 2026-05-08
Status: `PASS`
Report: `C:\Users\haolin6\Desktop\new project\reports\llamafactory_gpu_smoke_2026-05-06.json`
Selected training env: `C:\Users\haolin6\anaconda3\envs\new_project\python.exe`

## Stage Results

| Stage | Status | Log | Output Dir |
| --- | --- | --- | --- |
| `sft` | `PASS` | `C:\Users\haolin6\Desktop\new project\reports\llamafactory_sft_smoke_2026-05-06_002025.log` | `C:\Users\haolin6\Desktop\new project\saves\qwen3-4b\doc2dial-studentaid-lora-sft-smoke` |
| `dpo` | `PASS` | `C:\Users\haolin6\Desktop\new project\reports\llamafactory_dpo_smoke_2026-05-06_002052.log` | `C:\Users\haolin6\Desktop\new project\saves\qwen3-4b\preference-dpo-v2-smoke` |

## Errors

- None

## Warnings

- None

## Claim Boundary

Can claim:

- historical new_project GPU smoke evidence is internally consistent
- SFT and DPO smoke logs include cuda:0 and bf16 evidence
- reported train/eval metrics match output result files

Cannot claim:

- dedicated clean-room CUDA training reproduction is complete
- full-scale training quality is proven by smoke metrics
