# ARC3 Short-Horizon Route Recovery

> INVALIDATED: this pilot used the candidate action's post-execution board as
> a feature. That information is unavailable at pre-action decision time. Do
> not cite its score as model evidence.

Recorded: `2026-10-31T05:00:47.860655+00:00`

## Protocol

- Offsets: `[2]`
- Candidate recovery budget: `2` extra primitive actions
- Future route window: `8` actions
- Game-disjoint folds: `5`
- MDE: `0.050` absolute top-1

## Data

- Groups: `67`
- Candidates: `307`
- Positive candidates: `90`

## OOF result

| Metric | Value |
|---|---:|
| Top-1 recovery hit | 0.6269 |
| Random-hit | 0.2918 |
| Repeat-last top-1 | 0.5075 |
| Mean game delta | +0.3378 |
| Game W/T/L | 11/1/0 |
| Cluster bootstrap 95% | [+0.2453, +0.4211] |

## Decision

- Status: `invalidated_post_action_feature_leakage`
- Reason: candidate features used the post-execution board, which the runtime
  does not observe before choosing an action.

Official-public route-recovery pilot only. It is not a complete-game policy, hidden-score estimate, or authorization to train an adapter or request dev.
