# Interoperability

`src/agentcaliber/schemas` contains the proposed v1.0 experiment, run-result, and UTC trace-event envelopes. They are portable local contracts. Additive run extensions may be ignored by consumers. Incompatible meaning or structural changes require a new envelope version. A schema-and-run-aware tool can validate JSONL events with `agentcaliber trace path/to/events.jsonl --run-id RUN_ID`.

```powershell
agentcaliber run experiments/skill-selection.json --allow-exec --skillrouter C:/GitHub/SkillRouter --out results/router
agentcaliber run experiments/structured-verification.json --allow-exec --skillcontract C:/GitHub/SkillContract --out results/contract
```

SkillRouter uses `Catalog`, `Skill.from_dict`, and `Router.route`, including the returned dependency-ordered selection and catalog token estimate. SkillContract uses its public `Contract`, `CheckResult`, and `run` API on a synthetic quantity transfer. A correct rejection is a pass in the verification-classification experiment. The adapter uses trusted sibling source in separate processes. SkillContract's local PyYAML dependency must be present to run that experiment.

AgentBridge's handoff CLI, SkillFlow's plan/run/status workflow, and SkillForge's candidate lifecycle CLI were inspected. Their agent-level experiment protocols remain future work. ContextCompiler, SkillTrace, and AgentLab checkouts were unavailable. The trace format was exercised against local fixtures and generated events.
