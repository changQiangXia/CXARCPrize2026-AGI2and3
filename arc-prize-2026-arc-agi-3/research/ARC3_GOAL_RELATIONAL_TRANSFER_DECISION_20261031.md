# ARC3 relational goal-transfer decision

Recorded:

- UTC: `2026-10-31T07:22:00Z`
- UTC+8: `2026-10-31T15:22:00+08:00`

## Question

Can prior cleared levels of the same game support a generic observable goal
predicate that transfers exactly to the next level, without game ids or model
text?

This would supply the missing route-safety/progress signal for the tree
arbiter.

## Protocol

- 25 exact public optimal routes;
- 5,502 pre-action frames;
- 183 level boundaries;
- 0 replay errors;
- train predicates only on earlier levels of the same game;
- require at least two prior boundaries and more than ten prior negatives;
- evaluate on the untouched next level;
- no game id, action id, future frame, hidden score, or target-level input.

Three feature families were compared:

- `static`: the previous 35 global pixel features;
- `relational`: 1,428 colour-specific object geometry and pairwise relation
  features (contact, bbox overlap, centroid distance/alignment, containment,
  component count, count similarity);
- `combined`: 1,463 features.

Only one-feature threshold predicates of the form `feature >= t` or
`feature <= t` were allowed. Structural lower-edge, midpoint, and upper-edge
thresholds were retained to avoid hiding extrapolation choices.

## Results

| Family | Eligible targets | Targets with any candidate | Candidates | Candidate exact transfer | Any exact target | Games with success |
|---|---:|---:|---:|---:|---:|---:|
| static | 128 | 11 | 69 | **92.75%** | 10 | **2** |
| relational | 128 | 35 | 993 | 33.54% | 25 | 7 |
| combined | 128 | 35 | 1,062 | 37.38% | 25 | 7 |

Relational predicates found at least one target-level success in seven games:
`ar25`, `dc22`, `g50t`, `ls20`, `sb26`, `sc25`, `tu93`.

However:

- only 33.5% of relational candidates remained exact;
- 71.4% of the 35 candidate-bearing targets had some exact candidate, but the
  method has no target-valid way to choose which of the many candidates is
  correct;
- increasing the feature count from 35 to 1,428 increased candidate coverage
  but sharply reduced candidate precision;
- stable feature directions were still dominated by `sb26` and a few games;
- the apparent static 92.75% precision is concentrated in only `ls20` and
  `sb26`, confirming the previous warning.

## Decision

- `arc3-relational-threshold-goal-transfer`:
  **rejected_for_route_safety**;
- do not use the raw relational threshold family to gate safe-arbiter
  replacements;
- do not increase feature count further without a semantic candidate
  generator;
- do not create a candidate or request dev from this audit.

The result does not reject model-authored semantic predicates. It rejects
automatic blind feature-threshold synthesis as the missing progress signal.

Any future goal route should require:

1. a semantically constrained candidate family;
2. leave-one-prior-level-out validation before the target level;
3. success across at least five games;
4. high candidate precision, not only "some candidate was exact";
5. a target-valid way to select one predicate without peeking at the target.

Artifacts:

- `src/audit_arc3_goal_relational_transfer.py`
- `tests/test_audit_arc3_goal_relational_transfer.py`
- `research/ARC3_GOAL_RELATIONAL_TRANSFER_20261031.json`
- `research/ARC3_GOAL_RELATIONAL_TRANSFER_20261031.md`
