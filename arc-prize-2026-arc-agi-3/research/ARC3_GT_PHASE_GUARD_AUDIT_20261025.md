# ARC3 Human Replay Phase-Guard Audit

Created: `2026-10-25T10:25:23.273099+00:00`

One continuous human session per public game; attempts are kept separate after RESET. This is key-quality evidence, not a counterfactual score estimate.

## Dataset

- License: `CC BY 4.0`
- Source: https://www.kaggle.com/datasets/jihangli1121/arc-agi-3-replays-v1
- Replay files: `25`
- Games: `25`
- Reset-scoped attempts: `151`
- Action transitions: `14671`
- Effects: `{'gameplay_change': 13516, 'hud_only': 549, 'level_completed': 131, 'noop': 475}`

## Context comparison

| Policy | Failure groups | Games | Potential redundant actions | Later-success conflicts | Conflict rate |
|---|---:|---:|---:|---:|---:|
| `no_phase` | 152 | 21 | 213 | 15 | 9.9% |
| `recent_context_2` | 12 | 7 | 16 | 1 | 8.3% |
| `recent_context_3` | 4 | 4 | 6 | 0 | 0.0% |
| `recent_context_4` | 4 | 4 | 6 | 0 | 0.0% |
| `action_phase_4` | 24 | 7 | 25 | 0 | 0.0% |
| `action_phase_8` | 7 | 4 | 7 | 0 | 0.0% |

## Cross-source key comparison

| Policy | Model groups | Model opportunities | Model conflicts | Human groups | Human opportunities | Human conflicts |
|---|---:|---:|---:|---:|---:|---:|
| `no_phase` | 213 | 705 | 99 | 152 | 213 | 15 |
| `recent_context_2` | 89 | 361 | 6 | 12 | 16 | 1 |
| `recent_context_3` | 62 | 303 | 0 | 4 | 6 | 0 |
| `recent_context_4` | 46 | 257 | 0 | 4 | 6 | 0 |
| `action_phase_4` | 143 | 394 | 1 | 24 | 25 | 0 |
| `action_phase_8` | 110 | 259 | 0 | 7 | 7 | 0 |

## Context-3 to mod-4 paired coverage

| Panel | Absolute delta | Mean rate delta | 95% cluster lower | 95% cluster upper | W/T/L |
|---|---:|---:|---:|---:|---:|
| Model | 91 | 2.59% | 1.08% | 4.25% | 12/10/3 |
| Human | 19 | 0.08% | 0.01% | 0.15% | 6/18/1 |

## Model-panel comparison

| Source | Failure groups | Potential redundant actions | Potential action rate | Later-success conflicts |
|---|---:|---:|---:|---:|
| Model pass-0 | 62 | 303 | 8.15% | 0 |
| Human replay | 4 | 6 | 0.04% | 0 |

The human opportunity rate is `0.502%` of the model-panel rate.

## Selected context-3 action families

| Family | Failure groups | Potential redundant actions | Later-success conflicts |
|---|---:|---:|---:|
| `LEFT` | 2 | 4 | 0 |
| `RIGHT` | 2 | 2 | 0 |

## Decision

The context-3 key is conflict-free on the human panel, but it exposes only 6 potential actions across 4 games and no mouse actions. Human replay therefore does not reproduce the model panel's much higher opportunity rate. The guard remains a model-specific hypothesis, not a human-validated policy. Action-phase mod 4 has more model and human coverage, but its one known sk48 success after four actions makes it a diagnostic alternative rather than a drop-in replacement. Its paired coverage advantage over context 3 has a positive game-cluster lower bound on both panels.

- Contextual key safety supported: `True`
- Material human coverage supported: `False`
- Cross-source coverage transfer supported: `False`
- Recommended key status: `action_phase_4_diagnostic_only`
- Selected conflict rate: `0.0%`
- Selected potential redundant actions: `6`

This audit does not authorize policy training or a score claim.
