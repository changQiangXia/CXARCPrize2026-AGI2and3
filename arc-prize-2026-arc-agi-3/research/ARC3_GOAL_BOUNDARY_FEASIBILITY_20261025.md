# ARC3 Goal-Boundary Static-Feature Feasibility Audit

Recorded:

- UTC: `2026-10-25T07:42:58Z`
- UTC+8: `2026-10-25T15:42:58+08:00`
- Finalized UTC: `2026-10-25T07:43:41Z`

## Question

Can a generic classifier over static observable frame features detect when the
next action will complete the current level, without game identity?

## Method

Source: 25 verified public optimal routes replayed against their exact engines.

- `5,502` pre-action frames;
- `183` real level-boundary positives;
- positive rate: `3.326%`;
- 25-fold leave-one-game-out evaluation;
- no game ID, source, hidden score, action ID, or future frame input;
- no replay errors.

Static features:

- 16 color frequencies;
- palette count and entropy;
- background/active fraction;
- active bbox;
- border and interior activity;
- connected-component count, size, and largest-component share;
- horizontal/vertical symmetry;
- border entropy.

A class-balanced, standardized Logistic model was fitted independently for each
held-out game. A separate log-action-count baseline was used only as a sanity
check.

## Results

| Metric | Result |
|---|---:|
| pooled static visual AUC | `0.556` |
| mean per-game static AUC | `0.593` |
| median per-game static AUC | `0.598` |
| per-game AUC W/T/L vs `0.5` | `19/0/6` |
| static boundary rank top1 | `25.7%` |
| static boundary rank top3 | `47.0%` |
| log-action-count AUC | `0.567` |

The action-count model ranks the final step of every known route first. That is
monotonic by construction and circular, so it is not evidence that action count
can identify a goal online.

## Decision

`reject_static_goal_classifier`.

Static visual features carry weak aggregate signal and are not sufficient for a
goal predicate. A generic visual classifier would add another opaque policy
without meeting a useful AUC or boundary-ranking gate.

The next justified mechanism is not a learned static classifier. It is a
model-authored semantic goal predicate with deterministic observed-history
verification:

```text
model proposes predicate(frame, history) -> bool
runtime checks all known level boundaries -> true
runtime checks observed non-boundary frames -> false
first counterexample is returned
planning is rejected until the observed set passes exactly
```

This verifier should remain game-scoped and invalidated when observable
mechanism fingerprints change.

## Claim boundary

This is a game-disjoint public-route feasibility audit. It does not prove that
semantic predicates can be synthesized, does not solve hidden games, and does
not estimate complete-game RHAE.

Artifacts:

- `research/ARC3_GOAL_BOUNDARY_FEATURES.json`
- `src/audit_arc3_goal_boundary_features.py`
- `tests/test_audit_arc3_goal_boundary_features.py`

No kernel push, remote dev, submission, polling, or training is included.

## Implementation update

Recorded UTC: `2026-10-25T07:55:02Z`.

The verifier described above is now a local single-variable candidate:

`kaggle_kernels/candidate_duck_memory_goalpred_fork_retry_frontier_epistemic_lean/`

Treatment/control:

```text
ARC3_GOAL_PREDICATE_VERIFIER=1
ARC3_GOAL_PREDICATE_VERIFIER=0
```

Static validation and runtime integration pass. The predicate cannot execute
an action while being evaluated. The extended sandbox bootstrap now launches
from a temporary script because its `135,820`-byte payload exceeds Linux's
single-argument `128 KiB` limit.

This candidate has no complete-game model result or remote score. Full design,
test, and claim boundaries:

`research/ARC3_GOAL_PREDICATE_CANDIDATE_20261025.md`
