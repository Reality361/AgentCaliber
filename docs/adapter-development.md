# Adapter development

The runner provides a task workspace, public input, a bounded execution configuration, and explicit optional component paths. The adapter returns declared artifact paths, available local measurements, and the command when applicable. Missing artifacts reach the deterministic grader. Startup failure, timeout, and output cap violations are infrastructure errors.

The generic subprocess adapter takes an argument array with an absolute executable or the special first token `{python}`. Exact-token substitutions `{input}` and `{workspace}` identify paths inside the trial directory. Requires `--allow-exec`, plus `--allow-live` for the live mode. Custom executables must arrange their authentication through the selected runtime and enforce its native permissions. Pass public data only. The framework excludes most environment variables and does not persist child stdout or stderr. Command arguments and explicit artifacts may be saved.

The live protocol in [experiments](../experiments/live-skill-protocol.json) is unexecuted. Replace each executable token with a reviewed launcher. Both launchers must consume the same public input and write the requested JSON. Use the same model, tools, instructions, permissions, and time budget, and load the [triage skill](../examples/live-systematic-triage/SKILL.md) only in treatment. For defensible estimates, expand and freeze the case set before observing scores. Run the frozen configuration only after obtaining runtime authorization.

```powershell
agentcaliber validate experiments/live-skill-protocol.json
agentcaliber run reviewed-live-protocol.json --allow-exec --allow-live --out results/live
```
