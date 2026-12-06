# ARC-AGI-3 Serving Profile

- Generated: `2026-10-22T17:50:46.939318+00:00`
- Serve log: `/root/autodl-tmp/arc-prize-2026-arc-agi-3/remote_outputs/candidate_duck_dprime_v7/serve.log`
- Benchmark: `/root/autodl-tmp/arc-prize-2026-arc-agi-3/remote_outputs/candidate_duck_dprime_v7/benchmark.json`

## Request timing

| Metric | Value |
|---|---:|
| Requests | 394 |
| Input tokens | 16054303 |
| Cache hit rate | 93.61% |
| Median queue | 1.45 ms |
| Median initial prefill | 273.76 ms |
| Median post-prefill | 14574.59 ms |
| Median forward | 14994.87 ms |

## Serving path

| Metric | Value |
|---|---:|
| Initial-prefill share of forward | 1.78% |
| Post-prefill share of forward | 98.22% |
| Queue share of forward | 0.25% |
| Prefill CUDA-graph samples | 0/390 |
| Decode CUDA-graph samples | 940/940 |
| Decode median throughput | 490.36 tok/s |
| Speculative accept length | 2.600 |
| Speculative accept rate | 0.530 |

## Agent benchmark

| Metric | Value |
|---|---:|
| Games | 15 |
| Actions | 795 |
| Model-call actions | 186 |
| Zero-token actions | 609 |
| Generated tokens | 589959 |
| Model-call share of action wallclock | 99.49% |

## Request token usage

| Metric | Value |
|---|---:|
| Responses with usage | 379 |
| Prompt tokens | 15127826 |
| Completion tokens | 630794 |
| Cached prompt share | 93.52% |
| Image share of prompt | 13.97% |
| Reasoning share of completion | 87.41% |
| Length-terminated responses | 1 |

## Decode by batch size

| Batch | Samples | Median tok/s | Median accept length |
|---:|---:|---:|---:|
| 1 | 9 | 197.74 | 3.080 |
| 2 | 6 | 368.28 | 2.710 |
| 3 | 30 | 385.70 | 2.770 |
| 4 | 109 | 468.42 | 2.700 |
| 5 | 356 | 443.05 | 2.560 |
| 6 | 11 | 555.56 | 2.650 |
| 7 | 6 | 720.75 | 2.650 |
| 8 | 16 | 755.61 | 2.590 |
| 9 | 98 | 786.49 | 2.640 |
| 10 | 299 | 782.52 | 2.570 |

## CUDA graph shapes

- Configured: `[1, 2, 4, 7, 8, 9, 10]`
- Observed: `[1, 2, 3, 4, 5, 6, 7, 8, 9, 10]`
- Observed but not exact configured shapes: `[3, 5, 6]`

## Interpretation guard

- ReqTimeStats timings overlap when requests are concurrent.
- Decode rows are periodic samples, not counts of every decode step.
- A batch shape can use a padded CUDA graph even when it is not an exact configured shape.
