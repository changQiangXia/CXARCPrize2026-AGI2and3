# H69: Balanced Summary Interval

Registered at `2026-10-29 05:55 Asia/Shanghai`.

## Candidate

- Directory:
  `kaggle_kernels/arc3_pure_summary_current_balanced/`
- Kernel:
  `intoxicatinglips/arc3-memory-v3-pure-summary-current-balanced`
- Control: H68 bounded summary
- Notebook SHA-256:
  `1d2b59c24331e02932bc800e91ba6221d949da94098f24cf29c7afc51ac3dbf1`
- Notebook bytes: `628,981`

H69 changes one setting relative to H68:

`ARC3_SUMMARY_INTERVAL_TOKENS=12288`

The summary output cap remains `4096`, and replacement policy remains enabled.

## Frequency evidence

Recorded startup-hardened request traces, positive-growth proxy:

| Interval | Estimated triggers / 10 games | Mean/game | Max/game |
|---:|---:|---:|---:|
| 8,192 | 234 | 23.4 | 30 |
| 12,288 | 168 | 16.8 | 21 |
| 16,384 | 129 | 12.9 | 16 |
| 24,576 | 87 | 8.7 | 11 |

The 12,288 branch reduces total trigger exposure by `28.2%` and the busiest
game from 30 to 21, while remaining in a plausible compaction-frequency band.

## Interpretation

- 8,192 is closer to the public persistence harness's observed compaction
  frequency.
- 12,288 is the first lower-frequency branch with a meaningful reduction in
  summary-call overhead.
- The proxy cannot predict changed trajectories after summaries.

## Matched evaluation

Control: H68 at 8,192.

Treatment: H69 at 12,288.

Measure summary calls per game, summary latency, starvation, summary content
retention, score, levels, and wins.

Detailed interval tables:
`research/ARC3_SUMMARY_INTERVAL_AUDIT_20261029.md`

## Status

Builder and 28 fail-closed checks pass. The patched fake-agent runtime test
also executes the 12,288 interval with the 4,096 cap and confirms replacement
plus CURRENT repair. No remote dev or score exists.
