# ARC3 budget sensor public-log audit

Recorded: `2026-10-31T07:04:26.276370+00:00`

## Scope

- event files: `231`
- games: `19`
- prospective detection uses only the first 12 frames of an attempt
- low-budget trigger: estimate `<= 10`, confidence `>= 0.75`
- no model call, training, submission, or hidden-game access

## Aggregate

| Metric | Value |
|---|---:|
| Attempts | 1327 |
| Attempts with >=5 frames | 1186 |
| Attempts with a trigger | 61 |
| Trigger rate | 0.0514 |
| First-trigger rows | 61 |
| Median actions after trigger | 9.00 |
| Mean actions after trigger | 7.92 |
| Underpredicted by >2 | 4 |
| Post-trigger exact-repeat rate | 0.5085 |
| Post-trigger interior-change rate | 0.9752 |

## Per game

| Game | Attempts | Triggers | Trigger rate | Median after | Mean after | End reasons |
|---|---:|---:|---:|---:|---:|---|
| `ar25` | 105 | 5 | 0.0476 | 6.00 | 6.20 | `{'file_end': 5}` |
| `cn04` | 4 | 0 | 0.0000 | 0.00 | 0.00 | `{}` |
| `ft09` | 110 | 0 | 0.0000 | 0.00 | 0.00 | `{}` |
| `g50t` | 4 | 0 | 0.0000 | 0.00 | 0.00 | `{}` |
| `ka59` | 3 | 0 | 0.0000 | 0.00 | 0.00 | `{}` |
| `lf52` | 4 | 0 | 0.0000 | 0.00 | 0.00 | `{}` |
| `lp85` | 129 | 0 | 0.0000 | 0.00 | 0.00 | `{}` |
| `ls20` | 4 | 1 | 0.2500 | 32.00 | 32.00 | `{'file_end': 1}` |
| `r11l` | 60 | 0 | 0.0000 | 0.00 | 0.00 | `{}` |
| `re86` | 105 | 0 | 0.0000 | 0.00 | 0.00 | `{}` |
| `sb26` | 147 | 0 | 0.0000 | 0.00 | 0.00 | `{}` |
| `sc25` | 118 | 11 | 0.0932 | 6.00 | 6.73 | `{'game_over': 5, 'file_end': 6}` |
| `sk48` | 2 | 0 | 0.0000 | 0.00 | 0.00 | `{}` |
| `sp80` | 4 | 1 | 0.2500 | 10.00 | 10.00 | `{'game_over': 1}` |
| `tn36` | 3 | 2 | 0.6667 | 9.00 | 9.00 | `{'game_over': 2}` |
| `tr87` | 98 | 0 | 0.0000 | 0.00 | 0.00 | `{}` |
| `tu93` | 169 | 26 | 0.1538 | 9.00 | 8.04 | `{'game_over': 14, 'file_end': 12}` |
| `vc33` | 101 | 8 | 0.0792 | 4.50 | 4.88 | `{'game_over': 2, 'file_end': 6}` |
| `wa30` | 16 | 7 | 0.4375 | 10.00 | 10.00 | `{'game_over': 7}` |

## Claim boundary

This is retrospective exposure in recorded public runs. It establishes prospective detector coverage and trigger frequency, not model compliance, score gain, hidden-test transfer, or dev readiness.

