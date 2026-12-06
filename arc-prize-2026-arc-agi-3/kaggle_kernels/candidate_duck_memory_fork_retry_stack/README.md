# ARC3 Memory + Early Fork + Level-1 Retry Stack

> Superseded as P0 by `candidate_duck_memory_fork_retry_minimal`. This stack
> retains additional H14 operators and is preserved for ablation/reference.

This candidate is anchored on the scored memory-v3 base. Relative to the
memory-plus-H14 hypothesis-probe parent, it adds two completion-oriented
controls:

- one level-1 goal fork after eight actions;
- one level-1 RESET retry after 140 actions without completion.

The memory-plus-H14 control therefore remains a separate arm in the dev design;
`ARC3_HYPOTHESIS_PROBE=0` is the exact memory control, while
`ARC3_HYPOTHESIS_PROBE=1` with both fork/retry switches off is the H14 control.

## Controls

```text
ARC3_HYPOTHESIS_PROBE=1
EXPOSE_RESET=1
ARC3_HP_EARLY_FORK=1
ARC3_HP_LEVEL1_RETRY=1
```

Matched controls:

```text
stack off: ARC3_HYPOTHESIS_PROBE=0
fork off:  ARC3_HP_EARLY_FORK=0
retry off: ARC3_HP_LEVEL1_RETRY=0
```

## Evidence

Early fork at action 8:

- level-1 route rank-1: `6.7% -> 40.0%`;
- game-cluster rank-1 delta: `+33.3pp`;
- 95% CI: `[+13.3pp, +60.0pp]`;
- per-game W/T/L: `5/10/0` over 15 level-1 games.

Level-1 retry at action 140:

- legacy full-attempt coverage proxy: `12.40 -> 15.35` games;
- reachability-corrected coverage gain: `+1.37` games;
- reachability-corrected score proxy: `+0.157`, lower bound `+0.073`;
- reachability-corrected W/L/T: `14/1/10`;
- one-shot per game.

The older `+0.383` held-out score proxy assumed a reset was available for
every failed run. Only `131/500` public runs actually reached action 140.
The reachability-corrected proxy above is the current decision evidence.

## Claim boundary

These are local/public route and independent-pass proxies. The candidate has no
matching remote dev result and no confirmed improvement over the scored `30.23`
submission. Reliability ranking is the current P0 score direction in
`research/ARC3_CANDIDATE_PRIORITY_20261025.md`.

No push, remote dev, submission, polling, or training is performed here.

## Artifacts

| Artifact | SHA-256 |
|---|---|
| notebook | `90c8f678b4dd7ffdc139d2ef74ce8bc4e9ed4a34556fcbf7bb27c791c20567d1` |
| kernel metadata | `4df89e84000114a17bba816bea6785b9a7b9fb3b5c7e66b15e0e2592a96cf567` |
| early-fork audit JSON | `ccd174de58fc01f1d046f9ac838ef8b5966416544e4ca8a3a16576a87e169fa2` |

Static candidate validation:

`research/ARC3_FORK_RETRY_STACK_READINESS.json`

It passes all checks and is ready for a matched local/remote A/B. Remote dev
still requires explicit approval.
