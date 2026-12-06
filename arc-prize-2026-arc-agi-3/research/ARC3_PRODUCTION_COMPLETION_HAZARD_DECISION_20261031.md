# ARC3 Production Completion-Hazard Decision

Recorded:

- UTC: `2026-10-31T06:08:00Z`
- UTC+8: `2026-10-31T14:08:00+08:00`

## Objective

Test whether rich current-run observations can predict whether an unfinished
production game will complete at least one additional level, beyond a minimal
score/level/action-budget baseline.

## Data

- 231 archived production event files;
- samples every 20 actions after action 10;
- 1,600 evaluated game-disjoint samples;
- positive rate `85.69%`;
- 15 games with valid AUC evaluation.

## Result

| Metric | Result |
|---|---:|
| Minimal baseline AUC | **0.7024** |
| Rich completion-hazard AUC | 0.4814 |
| AUC delta | -22.09pp |
| Game W/T/L | 3 / 1 / 11 |
| Game-cluster 95% CI | [-23.36pp, -1.66pp] |

The rich model performs worse than random in aggregate and substantially worse
than the minimal progress baseline. The baseline itself is mostly a
remaining-progress proxy from score, level and recent action budget; extra board
and dynamics features add no transferable completion signal.

## Decision

Reject the current game-level completion-hazard direction.

- Do not build a scheduler from this model.
- Do not use its predictions to evict, deprioritize, reset, or terminate a game.
- Do not integrate a candidate or request dev.

This closes the proposed completion-hazard shortcut. Scheduler work would need
new counterfactual outcome labels or production telemetry, not another feature
model over the existing logs.

Evidence:

- `research/ARC3_PRODUCTION_COMPLETION_HAZARD_20261031.md`
- `research/ARC3_PRODUCTION_COMPLETION_HAZARD_20261031.json`
- `research/experiments/plans/arc3_production_completion_hazard_prereg.json`
