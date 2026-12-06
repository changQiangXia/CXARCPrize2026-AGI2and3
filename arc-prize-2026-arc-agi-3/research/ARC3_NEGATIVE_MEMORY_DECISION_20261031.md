# ARC3 exact negative-memory decision

Recorded:

- UTC: `2026-10-31T07:30:00Z`
- UTC+8: `2026-10-31T15:30:00+08:00`

## Question

Does a state-grounded negative-memory layer have enough exposure to justify a
candidate?

The proposed fact is:

```text
At this exact visible board, action X was already observed to do nothing.
Do not repeat X unless there is new evidence.
```

Unlike a model-authored rule, this is deterministic and requires no semantic
judgement.

## Method

Recorded request and event logs were joined across 24 completed run
directories:

- 25118 action events;
- 276 abrupt prompt-context cuts;
- 189 game traces;
- state identity excludes the outer four HUD/budget pixels;
- action identity includes exact MOUSE coordinates;
- a negative-memory opportunity requires the same state/action after a
  context cut where the earlier occurrence produced no interior gameplay
  change.

## Results

| Metric | Result |
|---|---:|
| Exact no-ops | 798 |
| Repeated state/actions | 1,157 |
| Repeats of previously refuted state/actions | 17 |
| Post-cut refuted repeats | **1** |
| Opportunity rate | **0.00398%** |
| Effective on repeat | 0 |
| Game over on repeat | 1 |
| Level complete on repeat | 0 |
| Runs with opportunity | 1 |
| Games with opportunity | 1 |

The single exact opportunity ended in `GAME_OVER`.

## Decision

- `arc3-exact-post-cut-negative-memory`:
  **rejected_sparse_exposure**;
- do not create a candidate from an exact state/action negative-memory
  reminder;
- do not request dev;
- the existing exact no-op guard/cycle-breaker results already cover this
  class more efficiently.

A broader "refuted belief" memory remains conceptually open, but it depends on
model-authored semantic facts and prompt compliance. The deterministic
state/action version that can be validated locally does not have enough reach.

## Claim boundary

This audits recorded public traces only. It does not estimate whether a
semantic negative-memory prompt could help hidden games; it establishes that
the exact state/action implementation has negligible post-cut exposure.
