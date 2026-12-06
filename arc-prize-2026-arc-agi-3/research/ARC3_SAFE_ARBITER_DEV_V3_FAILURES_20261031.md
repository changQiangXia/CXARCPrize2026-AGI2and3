# ARC3 Safe-Arbiter Dev v3 Failure Audit

- Games: `10`
- Wins: `5`
- Games near 45-minute cap: `6`
- Incomplete games: `ar25, r11l, re86, tu93, vc33`
- Incomplete last levels with adaptive stagnant gate: `0`

## Terminal classes

| Class | Games |
|---|---:|
| `normal_turn_at_budget_end` | 6 |
| `request_timeout` | 3 |
| `stop_requested` | 1 |

## Per-game

| Game | State | Levels | Actions | Wallclock | Cap fraction | Terminal class | Last-level actions | Stagnant |
|---|---|---:|---:|---:|---:|---|---:|---|
| `ar25` | `gave_up` | 6/8 | 263 | 2699.8s | 1.000 | `normal_turn_at_budget_end` | 58 | false |
| `ft09` | `won` | 6/6 | 164 | 2192.9s | 0.812 | `normal_turn_at_budget_end` | 19 | false |
| `lp85` | `won` | 8/8 | 169 | 1917.9s | 0.710 | `normal_turn_at_budget_end` | 46 | false |
| `r11l` | `gave_up` | 3/6 | 69 | 2654.0s | 0.983 | `request_timeout` | 3 | false |
| `re86` | `gave_up` | 5/8 | 491 | 2670.8s | 0.989 | `request_timeout` | 61 | false |
| `sb26` | `won` | 8/8 | 134 | 681.4s | 0.252 | `normal_turn_at_budget_end` | 17 | false |
| `sc25` | `won` | 6/6 | 328 | 2296.1s | 0.850 | `normal_turn_at_budget_end` | 102 | false |
| `tr87` | `won` | 6/6 | 384 | 2465.4s | 0.913 | `normal_turn_at_budget_end` | 182 | true |
| `tu93` | `gave_up` | 5/9 | 172 | 2665.8s | 0.987 | `stop_requested` | 23 | false |
| `vc33` | `gave_up` | 6/7 | 160 | 2662.6s | 0.986 | `request_timeout` | 21 | false |

The terminal transcript identifies request timeouts on `r11l`, `re86`, and `vc33`; several other incomplete games ended at the normal 45-minute boundary. This shifts the next intervention priority toward serving latency and context/tool-output pressure, not another long-stall prompt that adds tokens.
