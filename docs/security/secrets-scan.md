# Secrets scan: ItalianAppData

Date: 2026-12-12. Result: **no secrets found.** No blocker story is needed.

## What was checked
- All 26 commits on `main` (full history, every file except the PDFs), plus the working tree
  on `dataset-v8-full-course`.
- Patterns searched: AWS keys (AKIA...), Google/Firebase API keys (AIza...), GitHub tokens
  (ghp_, github_pat_), GitLab tokens (glpat-), Slack tokens (xox...), OpenAI-style keys (sk-...),
  private key blocks, and assignments of password, secret, api_key, token, client_secret,
  private_key, Authorization and Bearer headers.
- File names: .env files, *.pem, *.p12, google-services.json, service-account files,
  anything named secret, credential, key or token. None exist in history.
- IDE and CI files: `.idea/`, `tmp/.idea/` (including workspace.xml and deviceStreaming.xml),
  `.gitlab-ci.yml`, `build_library_json.js`. They hold no credentials or environment values.

## Housekeeping (not secrets)
- `.idea/` and `tmp/.idea/` are IDE settings that don't belong in a data repo. They can be
  removed and added to `.gitignore` in a normal commit; no history rewrite is needed.
- `tribeview-pp.html` is a privacy policy page for another app. It holds no secrets.

## If a secret is ever added
1. Treat it as exposed: rotate or revoke it at its provider first.
2. Move it to the CI provider's secret store (GitHub Actions secrets, GitLab CI variables)
   or a local `.env` that `.gitignore` excludes.
3. Purge it from history with `git filter-repo --replace-text` (or BFG), force-push, and ask
   anyone with a clone to re-clone. Rotation in step 1 is what actually protects you; the purge
   only stops new copies.
4. Re-run this scan: `git log --all -p -- . ':(exclude)*.pdf' | grep -inE '<patterns above>'`,
   or use gitleaks (`gitleaks detect --log-opts="--all"`).
