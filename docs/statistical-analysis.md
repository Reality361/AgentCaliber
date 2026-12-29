# Statistical analysis

Paired effects are treatment minus baseline. The analyzer computes a within-case average across repeats, then gives each case equal weight in the aggregate. It draws 2,000 seeded percentile bootstrap samples over case clusters, with at least five complete case clusters required for an interval. These intervals describe variation over the selected cases and are exploratory. Generalization requires an appropriate case-sampling design. Wilson intervals are emitted only for single-repeat summaries and assume independent cases and a binomial sampling model.

Condition summaries report absolute and relative changes where defined, medians, sample standard deviations, and interpolated 95th percentiles. Repeated-run disagreement counts cases with mixed statuses. Reported rates preserve denominators. An interval spanning zero means no clear direction in this sample. A suppressed interval indicates insufficient case clusters for that interval.

Version regression checks matched conditions and identical case fixtures and execution settings. Every scheduled comparison pair must be evaluated. User-defined aggregate, category, and case drop thresholds and the optional mean-latency threshold govern PASS, FAIL, and INCONCLUSIVE. This is an observed acceptance gate. It does not establish statistical equivalence, operational readiness, or a performance guarantee.
