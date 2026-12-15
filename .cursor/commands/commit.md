Follow these steps in order.

## 1. Check changes since last push

- Run `./scripts/commit-check-changes.sh` to list changes since the last push (it runs `git fetch` and `git diff` against the upstream branch), if that script exists.
- Or manually: `git fetch origin`, then `git diff --name-status origin/<branch>`.
- Summarize what changed (backend, frontend, config, env, docs, scripts, tests).

## 2. Update documentation if needed before any commit or push

Based on the changed files, update docs only when the change warrants it.

## 3. Update CHANGELOG

- Track all significant content changes in `draft-martin-retry-over-ipv6.md`.
- Do not care much about formatting changes unless they are significant.

## 4. Commit and push (protected `main`)

`main` is protected. Do **not** push commits directly to `main`.

- Run `git status` to confirm what will be committed.
- Create a feature branch from up-to-date `main` if you are on `main` (for example `chore/…`, `fix/…`, or `docs/…`).
- Stage all intended changes: `git add …` (or `git add -A` if the full set is correct).
- Commit with a clear message that describes the change (e.g. "Add X", "Fix Y", "Update docs for Z"). Prefer conventional-style messages.
- **Push the feature branch:** `git push -u origin HEAD`. You must run this with full permissions: use `required_permissions: ["all"]` when invoking the command, or the push will fail (Git cannot authenticate to GitHub from inside the sandbox and will report "could not read Username" / "Device not configured").
- Open a PR into `main` with `gh pr create` (full permissions), and return the PR URL.

Never commit secrets, `.env`, or other sensitive files. If the user has uncommitted changes they don't want to include, ask before staging.
