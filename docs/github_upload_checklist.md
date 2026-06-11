# GitHub Upload Checklist

This project directory contains both public repo files and local-only experiment assets. Use this checklist before the first GitHub push.

## Keep In Git

- `README.md`, `AGENTS.md`, `.gitignore`, `.gitattributes`
- `src/`, `tests/`, `configs/`, `web/`, `demos/`, `scripts/`
- `docs/`
- curated data under `data/eval/`, `data/knowledge/`, `data/processed/`, `data/preference/`, `data/sft/`, `data/llamafactory/`
- small summary reports under `reports/`, especially CSV/MD/JSON evidence files
- dependency manifests: `requirements-runtime.txt`, `requirements-dev.txt`, `requirements.txt`, `environment-*.yml`

## Keep Out Of Git

The `.gitignore` is set up to exclude these by default:

- local virtualenvs: `.venv*/`
- model weights and checkpoints: `models/`, `saves/`, `*.safetensors`, `*.pt`, `*.bin`, `*.onnx`
- external cloned repositories: `repos/`
- raw downloads and HF cache: `data/raw/`, `data/**/hf_cache/`
- heavy generated traces: `reports/experiments/`, `reports/**/*.jsonl`
- interview and resume-specific notes: `reports/interview/`, `reports/agentmockinterview_*`
- local logs/caches: `.cache/`, `.logs/`, `.tmp/`, `reports/runtime_logs/`
- personal resume/material files and top-level scratch `.txt` notes

Do not use `git add -f` for ignored model, checkpoint, venv, raw-data, or personal files.

## First-Time Git Commands

From `C:\Users\haolin6\Desktop\new project`:

```powershell
git init
git branch -M main
git status --short --ignored
git add .
git status --short
git commit -m "Initial public service routed agent demo"
```

If you use GitHub CLI:

```powershell
gh repo create public-service-policy-agent --public --source . --remote origin --push
```

If you do not use GitHub CLI, create an empty GitHub repository in the browser, then run the remote commands GitHub shows.

## Pre-Push Checks

Run the lightweight verification profile:

```powershell
python -m pip install -r requirements-dev.txt
python -m src.runtime.cli eval-review --embedding-backend tfidf --agent-backend native --response-mode template
python -m src.runtime.cli chat --review-loop --embedding-backend tfidf --agent-backend native --response-mode template --query "Medicare Part B late enrollment penalty 晚注册会不会有罚金？"
python -m pytest tests
```

Check staged file sizes before committing:

```powershell
git diff --cached --name-only | ForEach-Object { Get-Item $_ } | Sort-Object Length -Descending | Select-Object -First 30 Length,FullName
```

No staged file should be a model weight, checkpoint, venv file, external repository file, raw HF cache file, or personal resume artifact.
