# Local release verification

AgentCaliber 0.1.0 was exercised on Windows with Python 3.12.1. The offline suite passed 12 tests. It covers invalid configurations, reference reproducibility, interruption, subprocess timeout and output limits, evidence integrity, secret environment exclusion, statistics, regression verdicts, and report exports.

| Experiment | Mode | Baseline | Treatment or comparison |
|---|---|---:|---:|
| Artifact verification | Reference | 9/18 | 18/18 |
| Context budget | Reference | 0/18 | 18/18 |
| Skill selection | Reference versus actual SkillRouter | 0/18 | 18/18 |
| Verification classification | Reference versus actual SkillContract | 0/18 | 18/18 |
| Regression control | Reference version comparison | 18/18 | 9/18, FAIL |

The regression represents an intentionally injected defect. The exit code was 1 and the report identified three regressed cases. Each condition used six synthetic cases and three repeats. SkillContract measures correct verification classification, including correctly rejected items. The initial SkillRouter attempt encountered a mismatched catalog field in the reference adapter. That attempt remains in the local results directory. The table uses the repaired rerun.

The real component executions used local SkillRouter and SkillContract source. See the raw manifests and [interoperability notes](docs/interoperability.md). Reference results apply to the fixture suite. Live agent effectiveness remains unexecuted. Native integrations, SkillFlow and ContextCompiler experiments, judge rubrics, provider usage metrics, and hosted CI outcomes remain deferred or unverified. See [limitations](docs/limitations.md) and [research notes](docs/research.md).

The wheel was installed locally in a project virtual environment using the
existing jsonschema dependency. Its installed CLI passed the same 12 tests,
executed the demo, and produced HTML, Markdown, JSON, and CSV. A separate
check verified artifact hashes and HTML evidence links across all seven
final runs. The local wheel is in dist/agentcaliber-0.1.0-py3-none-any.whl.
