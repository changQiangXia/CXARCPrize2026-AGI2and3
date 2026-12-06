# ARC3 stuck-novel ranker decision

Recorded:

- UTC: `2026-10-31T08:35:00Z`
- UTC+8: `2026-10-31T16:35:00+08:00`
- Decision: `reject_stuck_novel_ranker`

## Question

Can a game-disjoint learned ranker choose one safe action that enters a novel
visible state at repeated/no-op checkpoints, while preserving public optimal
route actions?

## Dataset

- 231 public event files replayed through exact environments;
- 2,054 unique scoped repeated/no-op states;
- action counterfactuals generated from each exact pre-action state;
- 944 states retained for model evaluation after requiring at least two
  candidate actions and complete labels;
- 14 games in evaluation;
- features: relational frame/object geometry, action identity, and recent
  action history;
- 5 game-disjoint folds;
- HistGradientBoostingClassifier, depth/leaf complexity bounded;
- label: safe visible action that enters a state unseen in the current level.

## Results

| Arm | Safe effective | Safe novel | Immediate game over | Route match |
|---|---:|---:|---:|---:|
| learned | 94.60% | **64.41%** | 0.32% | **10.00%** |
| least-recent baseline | 94.60% | 56.57% | 0.64% | 9.23% |

Paired safe-novel result:

```text
wins / ties / losses = 165 / 688 / 91
mean safe-novel delta = +7.84pp
```

The model learns a real novelty effect, but the effect is below the
pre-registered +10pp gate.

More importantly, only `13/130` route-aligned states selected the optimal
public next action. Immediate novelty and safe board change remain different
from goal progress.

## Decision

- do not deploy the learned ranker as an automatic action override;
- do not use it as a progress or route-safety signal;
- do not combine it with safe-arbiter;
- do not create a candidate or request dev.

The learned model is retained only as evidence that:

1. repeated/no-op states frequently admit safe novel actions;
2. a generic visual ranker can improve novelty selection;
3. novelty selection alone is not route-safe.

Any future automation must add semantic goal verification or closed-loop
outcome evaluation, not another novelty classifier.

Artifacts:

- `src/audit_arc3_stuck_novel_ranker.py`
- `research/ARC3_STUCK_NOVEL_RANKER_20261031.json`
- `research/ARC3_STUCK_NOVEL_RANKER_20261031.md`
