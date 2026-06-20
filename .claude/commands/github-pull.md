---
name: github-pull
description: Pull the latest code + LFS data from the carbonBalance GitHub remote (git pull + git lfs pull), and document first-time clone setup on a new machine. Note bulky raw data is gitignored.
argument-hint: (no args) — run inside an existing clone to update
allowed-tools: Bash(git *), Bash(git lfs *), Bash(git-lfs *)
---

Sync this clone with the GitHub remote (`origin → https://github.com/mongbleu/carbonBalance.git`). The repo uses **Git LFS** for large binary inputs (`*.xlsx/*.shp/*.dbf/*.shx` per `.gitattributes`).

## When run inside an existing clone — update it
Execute in order; if a step fails, stop and report the error clearly:

1. `git lfs install` — ensure LFS hooks are active (idempotent; safe to re-run).
2. `git fetch origin`
3. `git status -sb` — confirm the current branch and how far behind `origin`.
4. `git pull --ff-only origin $(git branch --show-current)` — fast-forward to remote.
5. `git lfs pull` — fetch any LFS blobs that came as pointers.

Then report: branch name, new `HEAD` commit hash (`git log -1 --format='%h %s'`), and whether LFS objects were fetched.

> If `git pull --ff-only` fails (local commits/divergence), STOP and report — do not force or auto-merge; let the user decide (rebase/merge).

## First time on a NEW machine — clone setup (reference; run in a shell)
```bash
git lfs install                                            # once per machine
git clone https://github.com/mongbleu/carbonBalance.git
cd carbonBalance
git lfs pull                                               # only if LFS files show as pointers
conda env create -f env.yaml                               # env name: carbonBalance
```

## ⚠ What is NOT in the repo (gitignored — get separately)
A clone gives you all **code, scripts, notebooks, `.claude/`, processed outputs (`data/processed/`), ETS tables (`data/raw/others/ets_assoc/`), handoff/report bundles, `results/` snapshot, and small reference xlsx (LFS)**. The bulky raw inputs are kept local (see `.gitignore`) and must be re-downloaded or copied:
- `data/raw/factory/` (16 공장등록현황 xlsx, ~800 MB)
- `data/raw/CommunityEnergy/` (집단에너지편람 PDFs), `data/raw/*.pdf`, `data/raw/*.zip`
- `data/boundary2024/dongri_2024.*` (121 MB — or regenerate: `python scripts/build_dongri_boundary.py`)
- `data/raw/others/2014_분류결과.csv`
