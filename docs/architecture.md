# Architecture

The CLI converts command arguments into paths and execution options. The spec module validates Draft 2020-12 JSON Schema constraints and cross-field invariants. The runner generates a seeded schedule, creates a fresh temporary directory per trial, and passes only task input, case ID, and seed to the adapter workspace. Components run in a child process. Grade checks run in the parent after declared artifacts have been copied.

The runner writes a configuration and manifest before executing jobs, appends one normalized run record per scheduled trial, and writes completion data on orderly exit. The analysis module works from the saved run envelopes. The report module consumes the same statistics and links to run-local evidence. The trace importer validates the proposed event envelope independently of any trace backend.

Canonical JSON hashes identify local experiment configurations and artifacts. Reports are derived artifacts. Evaluation thresholds and reproducibility rules are documented alongside the protocol.
