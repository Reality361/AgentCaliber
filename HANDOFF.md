# AgentCaliber handoff

The repository contains a local v0.1.0 evaluation tool with a Python package and offline CLI. See the [release readiness record](RELEASE-READINESS.md) for verified outcomes and known deviations. See the [publication plan](PUBLICATION.md) for the owner-managed PowerShell commands.

```powershell
Set-Location C:/GitHub/AgentCaliber
python -m pip install .
agentcaliber demo --out results/handoff-demo
agentcaliber report results/handoff-demo --out results/handoff-demo/report.html
python -m unittest discover -s tests -v
```

The input is the versioned experiment JSON protocol. The output is the resolved configuration, manifest, JSONL run envelope, and per-trial files. The adapter sees only public trial inputs from the runner. The parent process independently grades saved artifacts. Analysis pairs case and repeat, and resamples case clusters. Report generation reads saved runs and requires no agent execution. The [architecture](docs/architecture.md) and [interoperability notes](docs/interoperability.md) describe the boundaries and schema locations.

The verified optional integrations are SkillRouter selection and SkillContract verification using the actual local APIs. Results include per-run artifacts, trace events, and component commit provenance where available. Live effectiveness and SkillFlow orchestration remain open. Before a live trial, pin the model and approved launcher, enforce filesystem isolation, and freeze a larger paired fixture set.
