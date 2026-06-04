---
description: Creates a new private GitHub repo, commits all files, and pushes.
argument-hint: <repo-name> "<commit message>"
---

Using bash, execute the following steps in order for the current directory.
Extract repo name and commit message from: $ARGUMENTS
(Format: first word = repo name, rest in quotes = commit message)

⚠ 이 프로젝트는 대용량 데이터(zip·shapefile·xlsx)를 포함한다. **`.gitignore`·`.gitattributes`(Git LFS)가 이미 설정됨** — raw/processed 데이터는 LFS로 추적, `*.zip`·`archive/`·`*.sr.lock`은 제외. init 전 `git lfs install` 필요.

Steps:
1. `git init` (skip if already initialized)
2. (검토 후) `.gitignore` 작성/갱신
3. `git add .`
4. `git commit -m "<commit message>"`
5. `gh repo create <repo-name> --private --source=. --remote=origin --push`

If any step fails, stop and report the error clearly.
Confirm success with the repo URL at the end.