---
name: agent-evaluation
description: Design and review controlled, evidence-backed agent evaluations. Use when comparing skills, assessing reliability, or checking a regression.
---

# Agent evaluation

1. Write a primary outcome, a hypothesis, a baseline, and one controlled intervention.
2. Freeze cases and hold grader criteria outside trial workspaces. Pair conditions on case and repeat, and record seeds and versions.
3. Inspect the installed CLI with `agentcaliber doctor`. If available, validate a JSON experiment and run it in a new result directory. Authorize live execution through the runtime owner.
4. Inspect artifact checks and count all scheduled outcomes. Show both verified yield and success among evaluated trials.
5. Compare quality and measured resources, report unavailable values, and examine each critical task or category.
6. Report case-level uncertainty, deviations, and evidence links. Preserve raw runs.

If AgentCaliber is unavailable, implement the same protocol with a local spreadsheet or JSONL ledger. Save every condition, case, repeat, outcome, and artifact reference. Compare within case before pooling.
