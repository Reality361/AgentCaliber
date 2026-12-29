# Reproducibility

The output directory contains the spec, manifest, append-only run records, completion status, and per-run artifacts and trace files. UUIDs, timestamps, and measured latency vary. Reference status and artifact hashes are reproducible under the same frozen fixtures. Component manifests capture local Git commit and dirty state when available.

```powershell
agentcaliber evidence results/demo
agentcaliber report results/demo --format json --out results/demo/analysis.json
agentcaliber regrade results/demo --spec experiments/artifact-verification.json --out results/demo/regraded.jsonl
```

Report regeneration reads existing records. Evidence inspection recalculates artifact hashes before reuse. Regrading writes a new ledger referencing both configurations and retains the original records. Regrading runner-level resource budgets is deferred. Keep report and evidence directories together when moving them. To obtain a release-grade record for a dirty component checkout, rerun using a pinned clean checkout.
