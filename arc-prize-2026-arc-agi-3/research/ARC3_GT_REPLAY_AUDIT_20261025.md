# ARC-AGI-3 GT Replay Audit

Created: `2026-10-25T10:15:29.881487+00:00`

The Kaggle fallback contains one continuous human session per public game, with in-session RESET and GAME_OVER events. It is not the official 342 independent replays, not a model run, and does not provide counterfactual model outcomes.

## Dataset

- License: `CC BY 4.0`
- Source: https://www.kaggle.com/datasets/jihangli1121/arc-agi-3-replays-v1
- Replay files: `25`
- JSONL lines: `14847`

## Aggregate behavior

- Games: `25`
- Attempts: `150`
- Resets: `125` (manual `80`, game-over `45`)
- Games won by session end: `25`
- Attempts reaching level 1: `111` (74.0%)
- Zero-level resets before 140 actions: `31`
- Zero-level resets at/after 140 actions: `1`
- Zero-level reset action distribution: `{'count': 32, 'mean': 33.40625, 'median': 20.0, 'p75': 36.0, 'p90': 67.10000000000002, 'max': 281}`
- All reset action distribution: `{'count': 125, 'mean': 81.928, 'median': 39, 'p75': 100.0, 'p90': 222.00000000000009, 'max': 544}`
- Reset max-level distribution: `{0: 32, 1: 11, 2: 6, 3: 16, 4: 16, 5: 8, 6: 10, 7: 17, 8: 9}`
- No-op/HUD response: `{'opportunities': 992, 'same_id': 583, 'same_exact': 192, 'changed_id': 409, 'next_effective': 566, 'exact_repeat_next_effective': 14, 'changed_exact_next_effective': 552, 'exact_repeat_rate': 0.1935483870967742, 'exact_repeat_next_effective_rate': 0.07291666666666667, 'changed_exact_next_effective_rate': 0.69}`
- Immediate next-attempt max-level comparison: `{'improved': 50, 'same': 75, 'worse': 0}`

| Game | Attempts | Resets | Manual | Game-over | Won | Max levels |
|---|---:|---:|---:|---:|---:|---:|
| `ar25` | 1 | 0 | 0 | 0 | True | 0 |
| `bp35` | 12 | 11 | 2 | 9 | True | 9 |
| `cd82` | 5 | 4 | 4 | 0 | True | 0 |
| `cn04` | 3 | 2 | 0 | 2 | True | 6 |
| `dc22` | 5 | 4 | 4 | 0 | True | 6 |
| `ft09` | 3 | 2 | 2 | 0 | True | 6 |
| `g50t` | 14 | 13 | 13 | 0 | True | 7 |
| `ka59` | 3 | 2 | 0 | 2 | True | 7 |
| `lf52` | 4 | 3 | 3 | 0 | True | 10 |
| `lp85` | 4 | 3 | 1 | 2 | True | 0 |
| `ls20` | 1 | 0 | 0 | 0 | True | 7 |
| `m0r0` | 6 | 5 | 4 | 1 | True | 6 |
| `r11l` | 1 | 0 | 0 | 0 | True | 6 |
| `re86` | 4 | 3 | 3 | 0 | True | 8 |
| `s5i5` | 13 | 12 | 12 | 0 | True | 8 |
| `sb26` | 4 | 3 | 3 | 0 | True | 0 |
| `sc25` | 3 | 2 | 2 | 0 | True | 0 |
| `sk48` | 3 | 2 | 1 | 1 | True | 8 |
| `sp80` | 5 | 4 | 0 | 4 | True | 6 |
| `su15` | 24 | 23 | 20 | 3 | True | 9 |
| `tn36` | 3 | 2 | 2 | 0 | True | 7 |
| `tr87` | 2 | 1 | 1 | 0 | True | 6 |
| `tu93` | 16 | 15 | 0 | 15 | True | 0 |
| `vc33` | 2 | 1 | 1 | 0 | True | 0 |
| `wa30` | 9 | 8 | 2 | 6 | True | 9 |

## Decision

One human session per game is insufficient for independent training or hidden-score claims. It is useful to compare the submitted model's RESET behavior with observed human recovery patterns. Humans reset level-1 attempts early: 31 of 32 zero-level resets occurred before 140 actions, with median 20 and p90 67. The one later reset does not justify a universal 140 threshold. Keep action-count retry as a model-specific tested hypothesis, not a human-derived rule. Humans rarely repeat a no-op/HUD action exactly, and exact repeats almost never become effective on the next action. This is an immediate-repeat signal, not validation of the context-3 phase key: the dedicated cross-source audit finds only 6 potential actions in 4 games under that key.

This dataset does not authorize policy training.
