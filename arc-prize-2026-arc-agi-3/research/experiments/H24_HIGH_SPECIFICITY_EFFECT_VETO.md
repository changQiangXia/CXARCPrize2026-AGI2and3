# H24: High-Specificity Control-Effect Veto

Recorded:

- UTC: `2026-10-25T06:20:00Z`
- UTC+8: `2026-10-25T14:20:00+08:00`

## Motivation

The existing Logistic effect model was calibrated for general AUC and failed
as an autonomous policy. A different question is whether a tree model can
identify a very small region where an action is almost certainly
no-op/HUD-only, then veto only that region.

This screen was developed from the official-public counterfactual labels and
tested immediately after the grouped-CV threshold audit. It was not
pre-registered as a standalone hypothesis; it is retained as negative evidence.

## Tree audit

The 160-tree ExtraTrees model uses the identical 14 observable features and
game-grouped folds as the Logistic effect model.

- grouped OOF AUC: `0.6691`;
- at `p(effective) < 0.05`: 45/2,259 actions (`1.99%` coverage);
- all 45 selected actions were no-op or HUD-only;
- zero selected actions were route-next actions;
- zero selected actions completed a level;
- however, the 45 records came from only two training games (`r11l`, `sb26`);
- the exported model is 1.39 MiB and pure-Python inference has zero parity gap.

## Complete-panel smoke

The guarded random policy preserved the random action draw except when the
selected control had tree probability below `0.05`. It then chose the
highest-probability safe control.

Parametric-25, 120 actions, seed `20261025`:

| Arm | Levels | Mean RHAE |
|---|---:|---:|
| random | 10 | `0.8158` |
| tree veto | 7 | `0.6006` |

- net level delta: `-3`;
- mean score delta: `-0.2152`;
- score W/T/L: `1/19/5`.

## Decision

Reject. High offline specificity did not transfer: the useful region appears
game-specific, and replacing an apparently unproductive action can remove a
goal-relevant setup action. Do not use the tree veto in the candidate; keep at
most the two probability files as diagnostic artifacts.

Artifacts:

- `models/arc3_counterfactual_effect_extratrees_v1.json`
- `research/ARC3_COUNTERFACTUAL_EFFECT_TREES_AUDIT.json`
- `research/ARC3_TREE_VETO_POLICY_SMOKE.json`
