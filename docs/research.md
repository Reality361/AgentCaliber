# Research and scope

| Source | Design reference |
|---|---|
| [AgentBench](https://github.com/THUDM/AgentBench) and [SkillsBench](https://github.com/benchflow-ai/skillsbench) | Environment and task benchmarks motivate reporting what is exercised by each task. AgentCaliber uses project-defined fixtures and controlled conditions. |
| [Inspect AI](https://inspect.aisi.org.uk/) and [OpenAI skill evaluation guidance](https://developers.openai.com/blog/eval-skills) | Inspect organizes the work around tasks, solvers and scorers. The OpenAI guidance describes skill-specific cases and graders. This project preserves adapter execution separately from artifact grading. |
| [Promptfoo](https://github.com/promptfoo/promptfoo) and [LM Evaluation Harness](https://github.com/EleutherAI/lm-evaluation-harness) | Assertion-driven comparisons and reusable tasks inform the CLI and portable result envelopes. |
| [AgentAssay](https://github.com/qualixar/agentassay) | Candidate for future direct comparison of statistical evaluation features. |
| [OpenTelemetry](https://opentelemetry.io/) | Span IDs and parent links are useful for correlating evidence. The local envelope makes no OpenTelemetry compatibility claim. |
| [Agent Skills specification](https://agentskills.io/specification) | YAML name and description front matter and a small instructional body guide the skill layout. |
| [Codex CLI](https://developers.openai.com/codex/cli/reference/) and [Claude Code CLI](https://code.claude.com/docs/en/cli-reference) | Runtime-specific integration needs a separately authorized protocol with verified installed interfaces. |

OpenAI's skill evaluation article, the Inspect documentation, and the Codex developer command page were reachable during preparation. Several other sources, including the GitHub API and Agent Skills specification, returned expired certificate errors. Those entries describe design references and intended research scope. Current versions, licensing metadata, and detailed feature-by-feature comparisons for the unreachable upstreams are unverified. The PyPI JSON endpoint returned 404 for the package name at the time of the check.

AgentCaliber implements its own fixture and analysis code and does not vendor sibling source or external benchmarks. The package uses jsonschema under its MIT license. Optional components use existing local checkouts and retain their own licenses. Review their current license terms before redistribution. This project is independent of the listed products and makes no novelty claim.
