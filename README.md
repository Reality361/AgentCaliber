# AgentCaliber

AgentCaliber runs controlled agent and component experiments, grades saved artifacts, compares outcomes and resources, and produces offline reports. It is a local evaluation tool for a defined task suite and experimental protocol.

## Quick start

Windows PowerShell, Python 3.11 or later.

```powershell
python -m pip install .
agentcaliber doctor
agentcaliber demo --out results/demo
agentcaliber report results/demo --out results/demo/report.html
Invoke-Item results/demo/report.html
```

The demo executes six synthetic record-transfer cases three times under each condition. The deliberately faulty reference strategy passed 9 of 18 trials. The copy strategy passed 18 of 18. Both conditions use the same field-level grader. [Release verification](RELEASE-READINESS.md) lists the other executed experiments and their scope.

```text
JSON protocol → paired trial schedule → isolated trial directory
             → saved artifacts and trace → deterministic checks
             → JSONL run records → analysis, regression verdict, reports
```

| Capability | Where to start |
|---|---|
| Define cases, checks, conditions, and budgets | [Experiment specification](docs/experiment-specification.md) |
| Interpret completion rates, task-cluster intervals, and Pareto results | [Evaluation methodology](docs/evaluation-methodology.md) |
| Run local SkillRouter and SkillContract evaluations | [Interoperability](docs/interoperability.md) |
| Inspect evidence, regrade outputs, and regenerate reports | [Reproducibility](docs/reproducibility.md) |
| Configure a trusted subprocess or live evaluation | [Adapter development](docs/adapter-development.md) |
| Compare the scope with related projects | [Research notes](docs/research.md) |

```powershell
agentcaliber validate experiments/context-budget.json
agentcaliber run experiments/context-budget.json --out results/context
agentcaliber compare results/context --metric verified_yield=max --metric context_bytes=min
agentcaliber report results/context --format markdown
python -m unittest discover -s tests -v
```

Generated files live under the chosen fresh output directory. Use `agentcaliber --help` for the available commands. The offline suite and packaged demo use synthetic data. See [security](SECURITY.md) for process isolation and evidence handling, and [limitations](docs/limitations.md) for deferred functionality. Contributions are covered in [CONTRIBUTING.md](CONTRIBUTING.md).
