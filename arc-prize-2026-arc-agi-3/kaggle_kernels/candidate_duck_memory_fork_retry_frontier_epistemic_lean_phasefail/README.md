# ARC3 Lean Phase-Aware Failure Memory

This private candidate adds one runtime mechanism to
`candidate_duck_memory_fork_retry_frontier_epistemic_lean`.

The failure-memory key contains:

```text
level
+ two-cell-inset frame hash
+ model-facing action signature
+ previous three observable (action, effect) transitions
```

Action aliases are canonicalized before keying and phase history
(`SPACE`/`ACTION5` -> `INTERACT`, `ACTION7` -> `UNDO`).

Only `noop` and `hud_only` effects are remembered. The guard:

- allows the first observed failure without interference;
- blocks the next exact key once;
- permits one explicit immediate reissue;
- keeps recovery-hint ranking behind a default-off switch because
  exact-engine ranking did not beat random legal actions;
- removes the key after a contradicting gameplay success;
- clears all keys on level transition or RESET;
- stores at most 128 keys in LRU order.

## Public audit

The audit covers 25 public pass-0 trajectories and 3,720 environment actions.

| Key policy | Failure groups | Games | Potential redundant actions | Later-success conflicts |
|---|---:|---:|---:|---:|
| frame + action only | 213 | 21 | 705 | 99 |
| + previous 2 transitions | 89 | 17 | 361 | 6 |
| + previous 3 transitions | 62 | 17 | 303 | 0 |
| + previous 4 transitions | 46 | 16 | 257 | 0 |

The candidate uses the previous three transitions. `303` is an upper-bound
opportunity count from an offline replay, not accepted actions saved in a live
policy.

## Recovery-hint counterfactual

The exact-engine one-step audit covers all 62 first repeated block points:

| Policy | Immediate gameplay-change rate |
|---|---:|
| first ranked hint | `72.6%` |
| any of two hints | `87.1%` |
| random legal-action expectation | `77.2%` |

First-hint minus random is `-4.65` percentage points, with a game-cluster
bootstrap lower bound of `-16.67` points. Only one block point had a causally
available success witness before refusal. Therefore the recovery-hint switch
is `0` by default; the failure guard remains active.

A later generic-policy extension also rejected inverse direction, other
direction, INTERACT switching, and non-MOUSE changes: each underperformed the
random legal-action immediate-effect expectation. Hints remain disabled.

## Claim boundary

The candidate is locally ready for a matched complete-engine experiment. It has
no remote dev or competition score, and the scored `30.23` result belongs to
memory-v3 rather than this candidate.

## Artifact hashes

| Artifact | SHA-256 |
|---|---|
| notebook | `31d0c359fa5e748f9dd099ff78b1b38c0759560b8b5b59d3fedac180391302cf` |
| kernel metadata | `54206030dd0329923e1a3e87223624722a21c87e064addb3c7eac9853b4261dd` |
| shared runtime module | `738f373e9a06039fd7ef5815d740be43b60957350ef51478a6dcd264f3920105` |

Build:

```bash
python3 -m src.build_arc3_phase_failure_lean_candidate --force
```

Validate:

```bash
python3 -m src.validate_arc3_frontier_epistemic_candidate \
  --candidate kaggle_kernels/candidate_duck_memory_fork_retry_frontier_epistemic_lean_phasefail \
  --output research/ARC3_PHASE_FAILURE_EPISTEMIC_READINESS.json

python3 -m src.validate_arc3_phase_failure_candidate
```

No kernel push, remote dev, submission, polling, or training is performed.
