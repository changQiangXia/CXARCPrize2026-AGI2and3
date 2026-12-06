# ARC3 Adaptive Goal-Reset Schedule Audit

- Benchmark SHA-256: `95ad9c4f98fe65b5639f86221a13164420b6cba75b85777eb323403bc8c371d4`
- Runs / games: `500` / `25`
- Levels completed / incomplete: `309` / `497`
- Actions: `68682`

## Checkpoint exposure

| Policy | Triggers | On completed | On incomplete | Completed levels touched | Incomplete levels touched |
|---|---:|---:|---:|---:|---:|
| `fixed_60` | 464 | 60 | 404 | 19 | 48 |
| `fixed_120` | 235 | 11 | 224 | 7 | 33 |
| `adaptive_60_else_120` | 341 | 26 | 315 | 13 | 43 |

Adaptive early trigger versus fixed 120:

- Additional incomplete levels touched: `10`
- Additional completed levels touched: `6`
- Early triggers: `208`

## P0 visible-stagnation sanity check

| First checkpoint | Gate | Checkpoints | Mean recent no-op | Mean unique boards |
|---:|---|---:|---:|---:|
| 60 | `stagnant_gate` | 3 | 0.115 | 0.885 |
| 60 | `nonstagnant_gate` | 19 | 0.095 | 0.908 |
| 120 | `stagnant_gate` | 2 | 0.172 | 0.828 |
| 120 | `nonstagnant_gate` | 10 | 0.100 | 0.853 |

The adaptive rule delays the first checkpoint from 60 to 120 unless recent actions are both low-entropy and bigram-repetitive. This is evidence for a better-timed intervention, not evidence that the intervention improves score.
