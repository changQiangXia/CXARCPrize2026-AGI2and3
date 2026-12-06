# ARC-AGI-3 Serving Comparison

- Generated: `2026-10-22T17:50:47.756905+00:00`
- Workload compatible: `False`
- Workloads differ; metric deltas are diagnostic and not A/B evidence.

| Metric | Control | Treatment | Relative | Verdict |
|---|---:|---:|---:|---|
| cache_hit_rate | 0.936135 | 0.926251 | -1.06% | regressed |
| initial_prefill_share | 0.0178344 | 0.020927 | +17.34% | regressed |
| decode_median_tokens_s | 490.36 | 770.34 | +57.10% | improved |
| decode_p90_tokens_s | 822.92 | 848.49 | +3.11% | improved |
| spec_accept_length | 2.6 | 2.63 | +1.15% | improved |
| model_call_tokens_s | 70.6624 | 66.3402 | -6.12% | regressed |
| request_ms_per_output_token | 12.9322 | 14.3191 | +10.72% | regressed |
| model_seconds_per_generated_token | 0.018573 | 0.0204946 | +10.35% | regressed |
