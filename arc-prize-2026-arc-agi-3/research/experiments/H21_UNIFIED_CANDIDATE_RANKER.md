# H21: Honest Unified Control/Click Candidate Ranker

Recorded:

- UTC: `2026-10-25T06:01:22Z`
- UTC+8: `2026-10-25T14:01:22+08:00`

## Pre-registration

- Hypothesis H1: a game-held-out ranker over legal controls plus non-border
  component-center click candidates improves the successful-route next-action
  proxy over the deterministic repeat/largest-component hybrid.
- Primary metric: grouped route-next top-1 state/action proxy.
- MDE: `+0.03` absolute top-1.
- Required evidence: at least 7 of 17 represented games improve, the
  game-cluster bootstrap lower bound is above zero, and the fixed 8-game
  validation split moves in the same direction.
- Kill rule: fewer than 7 game wins, lower confidence bound at or below zero,
  or fixed-validation regression.
- Cost ceiling: 30 minutes of local CPU/GPU.

## Candidate boundary

The candidate set is constructed without using the route's future action:

- all available legal controls;
- non-border component centers from the visible board;
- no oracle route coordinate;
- no candidate-order feature;
- no game ID, source family, level index, absolute route action index, or
  hidden state.

The route-next action is used only as the label. If the route next action is a
click that is not represented by a component center, the checkpoint is
excluded rather than receiving an oracle candidate.

## Leakage audit

The source click dataset intentionally puts the route-next coordinate first so
that every route click has a one-step counterfactual record. Treating that
record list as a runtime candidate set leaks the answer through candidate
order and candidate recall. This experiment therefore filters
`candidate_source == component_center`, sorts candidates deterministically by
type/action/coordinate, and drops component-order features.

## Status

Completed. Rejected. No candidate integration, Kaggle push, dev run,
submission, or polling loop was performed.

## Result

Candidate construction:

- 646 source checkpoints;
- 421 control-target and 32 runtime component-center click-target checkpoints
  accepted;
- 168 click targets excluded because the route coordinate was not a component
  center;
- 453 groups and 10,622 honest candidates across 20 games;
- deterministic repeat/nearest-click/largest-component baseline top-1
  `0.5762`.

Five-fold game-grouped results:

| Model | Median CV top-1 delta | Game W/T/L | Game-cluster lower bound | Decision |
|---|---:|---:|---:|---|
| Logistic | `+0.0177` | `3/17/0` | `0.0000` | Reject |
| ExtraTrees, 3 seeds | `-0.0199` | `3/11/6` to `3/12/5` | negative | Reject |
| HistGradientBoosting, 3 seeds | `0.0000` | `2/17/1` | `-0.0375` | Reject |

The fixed split showed a larger Logistic gain (`+0.0672`, `2/3/0`), but the
grouped CV did not reach the preregistered `+0.03` MDE and tree families did not
replicate it. This is a fixed-game split sensitivity, not a robust
score-climbing signal.

Decision: keep the deterministic repeat/continuation policy. Do not embed the
unified ranker in the candidate.

Artifacts:

- `research/ARC3_UNIFIED_CANDIDATE_RANKER.json`
- `src/audit_arc3_unified_candidate_ranker.py`
- `tests/test_audit_arc3_unified_candidate_ranker.py`
