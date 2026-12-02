---
name: git-workflow
description: Inspect and commit changes with git: status, diff, log, conventional commits.
tools: [git_status, git_diff, git_log, git_commit]
---
# Git workflow

1. `git_status` before and after changes; never commit unrelated files.
2. Review `git_diff` before committing; the diff must contain only intended changes.
3. Commit messages follow Conventional Commits: `fix(scope): summary`, `feat(scope): ...`,
   `docs: ...`, `test: ...`. Summary in imperative mood, under 72 characters.
4. One logical change per commit. Do not amend or rewrite history.
5. Never push, never change git config, never delete branches.
