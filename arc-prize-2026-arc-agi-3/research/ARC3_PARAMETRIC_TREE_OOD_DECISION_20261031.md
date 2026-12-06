# ARC3 Parametric Tree OOD Decision

Recorded:

- UTC: `2026-10-31T06:24:00Z`
- UTC+8: `2026-10-31T14:24:00+08:00`

## Scope

The v4 tree effect model was evaluated on the parametric-25 set at seed
`10000`. This set is licensed for evaluation, not training, and was not used to
fit the model.

- 25 games;
- 334 exact checkpoints from verified reference routes;
- offsets `2, 4, 8`;
- no replay errors.

## Immediate-effect result

| Metric | Result |
|---|---:|
| Top-1 gameplay effect | **96.41%** |
| Top-2 any gameplay effect | 98.50% |
| Route action gameplay effect | 100% |

The model does generalize the immediate-effect classification extremely well
to unseen parametric games.

## Route-safety fork

For every high-confidence replacement (`margin >= 0.25` and a different
top-1), both branches were replayed from the same exact state and followed by
the remaining verified route actions:

- forced replacements: `166`;
- actual route fork success: `100%`;
- tree replacement fork success: **1.81% (`3/166`)**.

Most replacements select an action that visibly changes the board but destroys
the route's subsequent state. Immediate effect is therefore not a progress-safe
arbiter signal in this OOD panel.

The fork suffix is biased toward the actual route action. It is not a
policy-independent estimate, but the contrast is large enough to reject the
claim that “high confidence + effective” is safe without further progress
validation.

## Decision

- `arc3-agi-boys-tree-effect-safe-arbiter`:
  **held_route_unsafe_ood**;
- do not promote safe-arbiter based on immediate-effect accuracy;
- do not request dev for this mechanism;
- if the tree direction is resumed, it must be paired with a short-horizon
  progress/safety gate, not an immediate-change classifier alone.

The public dev v3 result remains an observation, not a causal promotion
justification.

Evidence:

- `research/ARC3_PARAMETRIC_TREE_OOD_20261031.md`
- `research/ARC3_PARAMETRIC_TREE_OOD_20261031.json`
- `src/audit_arc3_parametric_tree_ood.py`
