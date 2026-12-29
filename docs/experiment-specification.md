# Experiment specification

AgentCaliber v0.1 reads UTF-8 JSON. Inspect [the bundled schema](../src/agentcaliber/schemas/experiment.json) or generate a starter file with `agentcaliber init my-experiment.json`. Duplicate keys, nonfinite numbers, unsafe portable paths, unknown fields, invalid modes, duplicate identifiers, and ambiguous condition definitions cause validation errors.

Each spec declares a schema version, experiment ID and version, question, primary hypothesis metric and direction, task inputs and independent checks, exactly one baseline, at least one treatment, and optional ablation conditions. The execution block controls repeats, seed, order, timeout, byte limits and an optional measurable context budget. Per-version regression thresholds and a default output directory are optional.

Checks apply to collected files using relative portable paths. Supported checks include existence, SHA-256, JSON equality, membership, numeric upper bounds, local JSON Schema validation, required-item retention, and unordered string-set equality. JSON checks can target a JSON Pointer. All checks must pass for verified success. Retention gives partial credit to the quality metric. Reference adapter inputs must match the particular strategy, as demonstrated in the bundled fixtures.

`schema_version` versions the envelope. The experiment version identifies changes to a given protocol or strategy. Resolved condition metadata, including optional declared version, model, and skills, is preserved verbatim. Adapter declarations for model and skills are descriptive metadata.
