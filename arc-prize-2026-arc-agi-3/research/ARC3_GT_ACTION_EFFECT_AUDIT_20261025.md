# ARC-AGI-3 GT Action-Effect Audit

Created: `2026-10-25T09:51:40.808874+00:00`

The table is a third-party derived artifact from one continuous human session per public game. This audit tests its supplied features, not the unavailable best.pth architecture or hidden-game transfer.

## Protocol

- Split: `leave one game out`
- Rows: `14672`
- Positive rows: `132` (0.900%)
- Features: `feature_keys[256], action_id, x, y`
- Excluded: `frame_delta (post-action outcome), level_progress (target), game_id`

## Overall

- ROC AUC: `0.504`
- Average precision: `0.0138`
- Prevalence baseline AP: `0.0090`

| Game | Positives | Top-1 | Top-5 | Top-10 | Median rank |
|---|---:|---:|---:|---:|---:|
| `bp35` | 9 | 1 | 1 | 1 | 205.0 |
| `cn04` | 7 | 0 | 0 | 0 | 129.0 |
| `dc22` | 6 | 0 | 0 | 0 | 977.0 |
| `ft09` | 6 | 0 | 0 | 0 | 56.0 |
| `g50t` | 7 | 0 | 1 | 1 | 120.0 |
| `ka59` | 7 | 0 | 0 | 0 | 616.0 |
| `lf52` | 10 | 0 | 1 | 1 | 393.5 |
| `ls20` | 7 | 0 | 0 | 0 | 219.0 |
| `m0r0` | 6 | 0 | 0 | 0 | 588.5 |
| `r11l` | 6 | 0 | 0 | 1 | 71.5 |
| `re86` | 8 | 0 | 0 | 0 | 306.0 |
| `s5i5` | 8 | 0 | 0 | 0 | 379.5 |
| `sk48` | 8 | 0 | 0 | 0 | 444.5 |
| `sp80` | 6 | 0 | 1 | 1 | 251.0 |
| `su15` | 9 | 0 | 0 | 0 | 327.0 |
| `tn36` | 7 | 0 | 0 | 1 | 135.0 |
| `tr87` | 6 | 0 | 0 | 1 | 192.0 |
| `wa30` | 9 | 0 | 0 | 0 | 378.0 |

## Decision

OOF ROC AUC is 0.504 and average precision is 0.0138 versus a 0.009 prevalence, effectively no actionable level-progress signal. Do not build or deploy a ranker from this feature table.
