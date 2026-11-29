# Performance comparison

Measurements use synthetic workloads on the same macOS ARM64 host and Python
3.12.14 environment. They are observations, not new acceptance thresholds.
Scientific expression order was retained; no scientific speedup is claimed.

## Test-runtime and memory correction

| Full-suite measure | Baseline | Refactored |
|---|---:|---:|
| Passed tests | 395 | 404 |
| Pytest elapsed time | 2,202.98 s | 59.22 s |
| Process wall time | 2,204.59 s | 60.03 s |
| Maximum resident set size | 1,264,156,672 bytes | 438,665,216 bytes |
| macOS peak physical footprint | 2,206,534,608 bytes | 461,047,536 bytes |

The approximately 97.3% reduction in suite elapsed time follows removal of
retained Qt test windows. Profiling the baseline found repeated stylesheet work
over those windows. Per-test closure/deferred deletion reduces accumulated
objects without changing production rendering. The approximately 65.3% reduction
in maximum RSS concerns the whole test process, not a measured change in dose
array memory. Physical footprint and RSS are distinct OS measures.

This is not a controlled interactive GUI latency benchmark. User-perceived viewer
responsiveness, large-volume peak allocation and clinical-workload scaling were
not measured. The suite now has nine additional tests, so its timing is also not
an identical-test-count microbenchmark.

## Synthetic scientific and cache workloads

The first three-repeat comparison suggested slower imports: median cold import
rose from 0.4540 s to 0.5585 s, and synthetic workflow time from 0.1619 s to
0.1719 s. Those observations remain in `baseline-performance.json` and
`after-performance-initial.json`; they were not discarded as passing results.

The timing question was investigated with nine-repeat runs after package
downloads completed. A separate local checkout of the actual baseline was
measured with the same interpreter and harness. Its production source was not
replaced by the refactored package. The baseline run preceded the refactored run;
these are sequential samples, not randomised experiments.

| Median, nine repeats | Baseline | Refactored | Change |
|---|---:|---:|---:|
| Synthetic physical/LQ/MLQ workflow | 0.161382 s | 0.160801 s | -0.36% |
| Cold P/Q basis construction | 0.002483 s | 0.002359 s | -4.96% |
| Warm basis access | 0.000644 s | 0.000600 s | -6.79% |
| Cold controller process import | 0.455952 s | 0.456775 s | +0.18% |

Every warm basis access reported a cache hit. Sub-millisecond basis differences
and sub-percent workflow/import differences are not evidence of a reproducible
optimisation. The larger initial import slowdown did not recur in this follow-up;
background load or cold-cache effects are plausible explanations, not established
causes. Raw samples and source identities are in
`performance-baseline-repeat.json` and `performance-after-repeat.json`.

## Reproduction

```bash
QT_QPA_PLATFORM=offscreen python tools/benchmark_refactoring.py performance.json --repeats 9
```

Run the same harness in each source checkout with identical dependency versions
and a quiet machine. The harness measures subprocess startup plus controller
import, not import alone. On macOS, `/usr/bin/time -l` around the coverage/pytest
command supplies full-process RSS and footprint. Other operating systems report
different memory measures; label them rather than treating them as equivalent.
