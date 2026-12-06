# ARC3 Parametric Tree OOD Audit

Recorded: `2026-10-31T06:17:55.081469+00:00`

## Scope

- parametric-25, seed `10000`, evaluation only
- offsets: `[2, 4, 8]`
- checkpoints: `334`
- games with rows: `20`

## Immediate-effect generalization

| Metric | Value |
|---|---:|
| Top-1 gameplay effect | 0.9641 |
| Top-2 any gameplay effect | 0.9850 |
| Route action gameplay effect | 1.0000 |
| Mean margin | 0.2700 |
| High-confidence route forks | 166 |
| Actual route fork success | 1.0000 |
| Tree route fork success | 0.0181 |
| Route preserved | 0.0181 |

## Per game

| Game | Checkpoints | Top-1 | Top-2 any |
|---|---:|---:|---:|
| `0c2b` | 18 | 1.0000 | 1.0000 |
| `2d8d` | 17 | 1.0000 | 1.0000 |
| `37fe` | 21 | 1.0000 | 1.0000 |
| `3d7c` | 19 | 1.0000 | 1.0000 |
| `4231` | 20 | 1.0000 | 1.0000 |
| `50a5` | 20 | 1.0000 | 1.0000 |
| `514b` | 5 | 1.0000 | 1.0000 |
| `58e3` | 18 | 1.0000 | 1.0000 |
| `7ce3` | 19 | 1.0000 | 1.0000 |
| `8d77` | 20 | 1.0000 | 1.0000 |
| `a72e` | 19 | 1.0000 | 1.0000 |
| `aaf2` | 11 | 0.8182 | 0.8182 |
| `ac5b` | 24 | 1.0000 | 1.0000 |
| `c563` | 17 | 1.0000 | 1.0000 |
| `ca43` | 20 | 1.0000 | 1.0000 |
| `d147` | 17 | 0.8235 | 0.8824 |
| `d77f` | 20 | 0.6500 | 0.9500 |
| `e526` | 6 | 1.0000 | 1.0000 |
| `e912` | 10 | 1.0000 | 1.0000 |
| `f0f2` | 13 | 1.0000 | 1.0000 |

## Claim boundary

Parametric-25 is evaluation-only and has not been used for training. Immediate gameplay-change labels are not complete-game RHAE or hidden-score evidence.

