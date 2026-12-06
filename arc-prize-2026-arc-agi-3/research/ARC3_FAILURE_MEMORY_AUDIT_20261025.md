# ARC3 Phase-Aware Failure Memory Audit

Recorded:

- UTC: `2026-10-25T07:09:32Z`
- UTC+8: `2026-10-25T15:09:32+08:00`

## Question

Can the current candidate remember repeated no-op/HUD-only failures without
blocking the same action when it later succeeds from a visually identical
state?

## Data and method

Source: 25 public Tufa pass-0 event streams, covering `3,720` real environment
actions.

The audit uses the fixed-border interior frame as the state key, the model-facing
action signature, and optional observable phase:

- no phase;
- the previous 2, 3, or 4 `(action, effect)` transitions;
- current-level action number modulo 4 or 8.

Action aliases are canonicalized before grouping and replay (`SPACE` and
`ACTION5` become `INTERACT`; `ACTION7` becomes `UNDO`). This removed the
cross-logging mismatch that initially left only 18 of 62 exact-engine
checkpoints evaluable; the corrected audit covers all 62 with zero replay
errors.

A repeated-failure group means the same key had an earlier no-op/HUD-only effect.
Potential savings charges one initial observation and counts later repeated
failures in the same group. It is not an accepted-action count from a deployed
policy.

## Results

| Policy | Failure groups | Games | Potential redundant actions | Action rate | Groups with later success |
|---|---:|---:|---:|---:|---:|
| no phase | 213 | 21 | 705 | `19.0%` | 99 |
| recent context 2 | 89 | 17 | 361 | `9.7%` | 6 |
| recent context 3 | 62 | 17 | 303 | `8.1%` | 0 |
| recent context 4 | 46 | 16 | 257 | `6.9%` | 0 |
| action phase mod 4 | 143 | 18 | 394 | `10.6%` | 1 |
| action phase mod 8 | 110 | 14 | 259 | `7.0%` | 0 |

Selected policy: the previous three `(action, effect)` transitions.

The largest game contributes `36.3%` of potential savings, so the signal is not
from one game, although `sc25` is the dominant single contributor.

### Retrospective witness audit

For the 62 repeated failure keys:

| Same-state/phase witness | Keys |
|---|---:|
| non-RESET gameplay-success alternative observed | 14 |
| RESET was the only success witness | 5 |
| only unsuccessful alternatives observed | 7 |
| no alternative observed | 36 |

This table is retrospective: it includes successes that appeared after the
first guard-triggering event and therefore would not be available online. It is
not valid evidence that the live hint path has `22.6%` coverage.

### Exact-engine recovery-hint audit

The exact public engines replayed all 62 first repeated block points with zero
frame/replay errors. The disabled experimental hint policy was evaluated as a
one-step counterfactual:

| Policy | Immediate gameplay-change rate |
|---|---:|
| first ranked hint | `72.6%` |
| any of two hints | `87.1%` |
| random legal-action expectation | `77.2%` |

First-hint minus random is `-4.65` percentage points; the game-cluster
bootstrap lower bound is `-16.67` points. In causal order, only one checkpoint
had a success witness available before the first refusal.

Decision: reject recovery-hint ranking as a default mechanism. Keep it in code
behind `ARC3_PHASE_FAILURE_HINTS=0` for explicit future experiments. The
failure guard itself remains enabled in the standalone candidate.

## Decision

Failure-aware memory has enough local signal to justify a guarded runtime
experiment, but the no-phase form is unsafe:

- `99/213` no-phase groups later produced a gameplay success;
- a permanent frame/action blacklist would therefore reject useful actions;
- recent context removes every observed later-success conflict in this panel.

The runtime integration includes:

- one-observation override;
- level-scoped invalidation on completion or RESET;
- immediate invalidation after a contradicting success;
- a bounded LRU key store;
- recovery hints implemented but disabled after exact-engine counterfactuals
  failed to beat random legal-action expectation;
- a default-off matched switch;
- telemetry for blocks, overrides, successes after refusal, and action savings.

It is not an autonomous policy or a permanent blacklist. The implementation is
default-off in the shared runtime module and explicitly enabled only in:

`kaggle_kernels/candidate_duck_memory_fork_retry_frontier_epistemic_lean_phasefail/`

The standalone candidate validator passes. Complete-engine evaluation remains
unverified.

Integration refreshed UTC: `2026-10-25T07:33:21Z`
Cross-source audit refreshed UTC: `2026-10-25T10:16:00Z`

Artifact hashes:

| Artifact | SHA-256 |
|---|---|
| candidate notebook | `98fb552e3bdf1ef6d2d67caa27f70f9e6e94ac53bc09dbdc718497105f4f5fa5` |
| kernel metadata | `54206030dd0329923e1a3e87223624722a21c87e064addb3c7eac9853b4261dd` |
| shared runtime module | `15e6c7090707f19b31f3e9bc72f79972a3904ed7967cd537d8ea56305cb415c6` |

The base Python and isolated Kaggle Python full suites both pass `378/378`.
The frontier factorial was rebuilt against the same default-off runtime module;
all four arms and all matched switch pairs validate.

## Claim boundary

This is an offline audit over public trajectories. The `303` potential actions
are an upper-bound opportunity count, not accepted actions saved in a live
policy, and they do not establish hidden-score gain. Runtime integration passes
static and unit gates; complete-engine evaluation remains unverified.

The mouse action signature is now canonicalized across execution summaries
and guard entry, so `MOUSE(ROW=r, COL=c)`, `MOUSE(r,c)`, and dictionary
coordinates cannot split one click into different phase keys. Replaying the
model panel preserved the `62` groups and `303` opportunities.

A separate audit now applies the same reset-scoped context-3 key to `14,671`
human transitions. It finds only `4` repeated-failure groups, `6` potential
redundant actions, zero later-success conflicts, and no mouse actions. The
human potential-action rate is `0.041%`, versus `8.15%` on the model panel.
Human replay therefore supports immediate-repeat behavior but not transfer of
the current context-3 key's coverage. See
`research/ARC3_GT_PHASE_GUARD_AUDIT_20261025.md`.

Artifacts:

- `research/ARC3_FAILURE_MEMORY_AUDIT.json`
- `research/ARC3_PHASE_HINT_COUNTERFACTUAL.json`
- `src/audit_arc3_failure_memory.py`
- `src/audit_arc3_gt_phase_guard.py`
- `src/audit_arc3_phase_hint_counterfactual.py`
- `tests/test_audit_arc3_failure_memory.py`
- `tests/test_audit_arc3_phase_hint_counterfactual.py`
- `kaggle_kernels/candidate_duck_memory_fork_retry_frontier_epistemic_lean_phasefail/`
- `research/DEV_REQUEST_PHASE_FAILURE.md`
- `research/ARC3_PHASE_FAILURE_CANDIDATE_READINESS.json`
- `research/ARC3_PHASE_FAILURE_EPISTEMIC_READINESS.json`

No kernel push, remote dev, submission, polling, or training is included.
