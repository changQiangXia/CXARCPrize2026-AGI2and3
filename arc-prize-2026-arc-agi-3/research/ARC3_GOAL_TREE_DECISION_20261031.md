# ARC3 shallow goal-tree decision

Recorded:

- UTC: `2026-10-31T07:42:00Z`
- UTC+8: `2026-10-31T15:42:00+08:00`

## Question

Can a tiny logical goal model learned from earlier levels supply a usable
future-level goal-boundary ranker?

The audit used one decision tree per target level:

- training: earlier levels of the same game only;
- support: at least two prior boundaries and eleven prior negatives;
- depths: `1, 2, 3, 4`;
- feature families: static 35, relational 1,428, combined 1,463;
- untouched target: the next level;
- primary metric: game-boundary AUC/ranking on that target.

The promotion gate was pre-registered:

- at least 80% of eligible targets have a tree that exactly fits prior levels;
- mean target AUC at least `0.75`;
- at least eight games have mean AUC at least `0.75`;
- exact target rate at least `0.50`.

## Best conditional rows

| Family / depth | Prior-exact targets | Mean target AUC | Target AUC >= .75 | Boundary top1 | Exact target | Games AUC >= .75 |
|---|---:|---:|---:|---:|---:|---:|
| static / 2 | 20/128 | 0.795 | 12 | 10 | 10 | 3 |
| relational / 1 | 35/128 | 0.773 | 20 | 17 | 17 | 8 |
| relational / 2 | 64/128 | **0.736** | 32 | 21 | 21 | **10** |
| combined / 2 | 65/128 | 0.728 | 33 | 21 | 21 | **11** |

Deeper trees increase the number of prior-exact fits but reduce target
ranking quality. The best coverage/depth variants remain below the AUC gate,
and exact boundary ranking is inconsistent.

## Decision

- `arc3-shallow-goal-tree-transfer`:
  **rejected**;
- do not use these trees as the safe-arbiter progress gate;
- do not use them to define level completion or route safety;
- do not create a candidate or request dev;
- stop blind automatic goal-feature synthesis.

The only remaining credible goal route is a semantically constrained,
model-authored predicate with exact observed-history verification. A future
attempt must be judged by target-valid prediction quality, not by fitting the
already observed levels.

Artifacts:

- `src/audit_arc3_goal_tree_transfer.py`
- `tests/test_audit_arc3_goal_tree_transfer.py`
- `research/ARC3_GOAL_TREE_TRANSFER_20261031.json`
- `research/ARC3_GOAL_TREE_TRANSFER_20261031.md`
