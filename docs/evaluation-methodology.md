# Evaluation methodology

The comparison unit is the shared case and repeat index. The runner pairs equivalent public inputs and seeds across conditions. Randomized ordering shuffles conditions within a pair. Counterbalancing rotates the condition order by repeat index. Three repeats across two conditions yield a minor order imbalance. Repeated component startup is included in the measured latency.

A pass requires all declared deterministic checks. A fail is an evaluated result which did not meet those criteria. Errors, blocks, skipped and missing trials remain in the results. Success rate divides passes by evaluated trials. Verified yield divides passes by all planned trials. Resource summaries use available observations and expose their counts. Pareto points require complete coverage for each selected measurement. Cost per verified pass is emitted only when every planned cost is available and at least one pass exists.

See [Statistical analysis](statistical-analysis.md) for interval assumptions and regression interpretation. Select resource directions using repeated `--metric NAME=min|max` arguments. The default frontier maximizes verified yield and minimizes mean local latency. Catalog token costs are estimates derived from synthetic metadata.
