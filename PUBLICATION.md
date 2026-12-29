# Manual GitHub publication

The target directory started empty and has no inherited Git history. These commands assume a new local repository in that directory. Run them in PowerShell. Stop after any failed review, test, or Git command. Results, virtual environments, and release wheels are local build outputs.

## Batch 1 — Installable evaluation framework

This batch keeps the package, bundled data and schemas, CLI, library modules and tests together so the initial commit installs and runs.

```powershell
Set-Location C:\GitHub\AgentCaliber
git init -b main
git add -- .gitignore LICENSE pyproject.toml README.md src/agentcaliber tests/test_workflow.py
git diff --cached --stat
git diff --cached
git diff --cached --check
python -m pip install .
python -m unittest discover -s tests -v
git commit -m "feat: establish the AgentCaliber offline evaluation framework"
```

## Batch 2 — Executable studies and offline CI

```powershell
git add -- experiments examples skills .github/workflows/offline.yml
git diff --cached --stat
git diff --cached
git diff --cached --check
agentcaliber validate experiments/context-budget.json
agentcaliber demo --out results/publication-demo
agentcaliber report results/publication-demo --out results/publication-demo/report.html
git commit -m "feat: add executable studies, evaluation skills, and offline CI"
```

## Batch 3 — Release and handoff documentation

```powershell
git add -- AGENTS.md CHANGELOG.md CITATION.cff CONTRIBUTING.md SECURITY.md HANDOFF.md RELEASE-READINESS.md PUBLICATION.md docs
git diff --cached --stat
git diff --cached
git diff --cached --check
python -m unittest discover -s tests -v
git commit -m "docs: prepare the AgentCaliber 0.1.0 release"
git status --short --branch
git log --oneline -3
```

## New public remote

After reviewing all three commits, use GitHub CLI authenticated as the owner. This creates an empty remote and connects it locally. Pushing is a separate step.

```powershell
gh auth status
gh repo create Reality361/AgentCaliber --public --source . --remote origin --description "A local-first framework for empirical agent evaluation, reliability engineering, controlled experiments, and resource-aware performance analysis."
```

## Existing remote

If the repository was already created, connect it to the verified local checkout.

```powershell
git remote -v
git remote add origin https://github.com/Reality361/AgentCaliber.git
git fetch origin
git branch --remotes
```

If origin already points to the intended repository, omit the add command. If the remote has commits, review the divergence with `git log --oneline --left-right main...origin/main` before integrating any history. Do not force-push.

## Push and repository settings

```powershell
git remote get-url origin
git status --short --branch
git push --set-upstream origin main
gh repo edit Reality361/AgentCaliber --description "A local-first framework for empirical agent evaluation, reliability engineering, controlled experiments, and resource-aware performance analysis." --add-topic agent-evaluation,ai-agents,reproducibility,reliability-engineering
gh run list --repo Reality361/AgentCaliber --workflow offline.yml
```

After hosted CI and owner review, tag the exact verified commit and publish the tag.

```powershell
git tag -a v0.1.0 -m "AgentCaliber 0.1.0"
git push origin refs/tags/v0.1.0
```
