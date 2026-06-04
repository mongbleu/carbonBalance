---
description: Stages all changes, commits, and pushes to the current branch of the existing remote repo.
argument-hint: "<commit message>"
---

Using bash, execute the following steps in order:

1. `git add .`
2. `git commit -m "$ARGUMENTS"`
3. `git push origin <current branch>`

Get the current branch name with `git branch --show-current`.
If any step fails, stop and report the error clearly.
Confirm success with branch name and commit hash at the end.