# ARC-AGI-3 Serving Profile

- Generated: `2026-10-22T17:45:46.910250+00:00`
- Serve log: `/root/autodl-tmp/arc-prize-2026-arc-agi-3/remote_outputs/candidate_duck_dprime_v8/serve.log`
- Benchmark: `/root/autodl-tmp/arc-prize-2026-arc-agi-3/remote_outputs/candidate_duck_dprime_v8/benchmark.json`

## Request timing

| Metric | Value |
|---|---:|
| Requests | 442 |
| Input tokens | 23190185 |
| Cache hit rate | 92.63% |
| Median queue | 1.59 ms |
| Median initial prefill | 288.33 ms |
| Median post-prefill | 15509.21 ms |
| Median forward | 16068.51 ms |

## Serving path

| Metric | Value |
|---|---:|
| Initial-prefill share of forward | 2.09% |
| Post-prefill share of forward | 97.91% |
| Queue share of forward | 0.68% |
| Prefill CUDA-graph samples | 0/504 |
| Decode CUDA-graph samples | 819/819 |
| Decode median throughput | 770.34 tok/s |
| Speculative accept length | 2.630 |
| Speculative accept rate | 0.540 |

## Agent benchmark

| Metric | Value |
|---|---:|
| Games | 15 |
| Actions | 834 |
| Model-call actions | 205 |
| Zero-token actions | 629 |
| Generated tokens | 734998 |
| Model-call share of action wallclock | 99.50% |

## Request token usage

| Metric | Value |
|---|---:|
| Responses with usage | 429 |
| Prompt tokens | 22686758 |
| Completion tokens | 789824 |
| Cached prompt share | 92.84% |
| Image share of prompt | 14.20% |
| Reasoning share of completion | 88.07% |
| Length-terminated responses | 3 |

## Decode by batch size

| Batch | Samples | Median tok/s | Median accept length |
|---:|---:|---:|---:|
| 1 | 10 | 188.48 | 2.850 |
| 2 | 2 | 289.10 | 2.770 |
| 3 | 3 | 350.47 | 2.690 |
| 4 | 3 | 497.27 | 2.880 |
| 5 | 4 | 480.02 | 2.650 |
| 6 | 4 | 673.98 | 2.810 |
| 7 | 9 | 733.26 | 2.790 |
| 8 | 61 | 741.27 | 2.670 |
| 9 | 208 | 767.04 | 2.650 |
| 10 | 515 | 792.52 | 2.620 |

## CUDA graph shapes

- Configured: `[1, 2, 4, 7, 8, 9, 10]`
- Observed: `[1, 2, 3, 4, 5, 6, 7, 8, 9, 10]`
- Observed but not exact configured shapes: `[3, 5, 6]`

## Interpretation guard

- ReqTimeStats timings overlap when requests are concurrent.
- Decode rows are periodic samples, not counts of every decode step.
- A batch shape can use a padded CUDA graph even when it is not an exact configured shape.
