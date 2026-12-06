# ARC3 summary interval exposure audit

Recorded at `2026-10-29 05:55 Asia/Shanghai`.

## Method

For each game, use positive changes in recorded request `prompt_tokens` as a
proxy for newly added context. Accumulate until an interval threshold is
reached, record one summary trigger, then reset. Prompt drops from trimming add
nothing.

This is a frequency proxy. It is not an exact replay of the harness message
counter and cannot predict the trajectory after summaries change.

## Startup-hardened base

| Interval | Triggers / 10 games | Mean/game | Min | Max | Ratio to 8k |
|---:|---:|---:|---:|---:|---:|
| 8,192 | 234 | 23.4 | 12 | 30 | 1.000 |
| 12,288 | 168 | 16.8 | 9 | 21 | 0.718 |
| 16,384 | 129 | 12.9 | 7 | 16 | 0.551 |
| 24,576 | 87 | 8.7 | 4 | 11 | 0.372 |
| 32,768 | 65 | 6.5 | 3 | 8 | 0.278 |
| 49,152 | 43 | 4.3 | 2 | 6 | 0.184 |

## Adaptive-floor base

| Interval | Triggers / 10 games | Mean/game | Min | Max |
|---:|---:|---:|---:|---:|
| 8,192 | 216 | 21.6 | 11 | 30 |
| 12,288 | 154 | 15.4 | 7 | 21 |
| 16,384 | 116 | 11.6 | 5 | 16 |
| 24,576 | 81 | 8.1 | 4 | 11 |

## Decision

- H68 keeps 8,192 as the public-frequency-aligned branch.
- H69 uses 12,288 as the first meaningful lower-frequency branch.
- The proxy does not justify jumping directly to 24k or 32k before a matched
  dev because those cut exposure by more than 60%.

Raw artifact:
`research/ARC3_SUMMARY_INTERVAL_AUDIT.json`
