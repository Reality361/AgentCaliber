# Limitations

The first release uses JSON experiment specifications and small synthetic fixture suites. The checked-in protocols characterize the implementations and inputs they exercise. Native Codex and Claude integrations, SkillFlow orchestration comparisons, ContextCompiler integration, rubric and model judges, provider usage ingestion, and a cross-provider live study are deferred. The subprocess interface is available for reviewed custom launchers.

The default CLI receives no provider token, cost, or human-assistance measurements. Key names and trial directories alone cannot guarantee secret isolation. Use OS-enforced isolation for an untrusted runtime, and keep audience-sensitive results local. See [SECURITY.md](../SECURITY.md). The release includes a CI configuration. Hosted runs require publication.

Interruption during an active managed trial records its status and skips remaining slots. A hard kill or interruption during storage can leave incomplete results. No automatic resume or crash recovery is provided. Preserve incomplete ledgers as evidence.
