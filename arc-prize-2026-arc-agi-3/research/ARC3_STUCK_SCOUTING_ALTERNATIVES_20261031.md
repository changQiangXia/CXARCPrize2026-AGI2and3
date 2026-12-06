# ARC3 stuck-state scouting alternatives

Recorded: `2026-10-31T07:45:36.176890+00:00`

## Method

- event files: `231`
- usable files: `231`
- games: `19`
- replay exact public environments
- probe alternative primitive controls at repeated states or after no-op
- safe means visible non-HUD gameplay change without immediate game over

## Results

| Metric | Value |
|---|---:|
| Actions | 31902 |
| Trigger states | 4191 |
| Scouting scope states | 3159 |
| States with safe alternative | 2231 |
| Safe-alternative rate | 0.7062 |
| Unique scoped states | 2054 |
| Unique safe-effective states | 1405 |
| Unique safe-effective rate | 0.6840 |
| Unique safe-novel states | 1218 |
| Unique safe-novel rate | 0.5930 |
| Immediate level completion | 0 |
| All alternatives unsafe | 13 |
| Games with safe alternative | 14 |

## Deterministic single-action policies

| Policy | States | Safe effective | Safe novel | Game over | No-op/HUD |
|---|---:|---:|---:|---:|---:|
| `least_recent` | 1413 | 1314 | 804 | 11 | 88 |
| `least_frequent_level` | 1413 | 1314 | 780 | 12 | 87 |
| `cycle_next` | 1413 | 1323 | 684 | 11 | 79 |
| `tree_top1` | 1017 | 1002 | 367 | 5 | 10 |
| `tree_top1_margin_025` | 633 | 628 | 225 | 4 | 1 |

Observed public counterfactual probes only. A safe one-step change is not proof of useful route progress or score gain.

