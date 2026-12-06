# H15: Early Level-1 Goal Fork

Registered:

- UTC: `2026-10-24T19:46:41Z`
- UTC+8: `2026-10-25T03:46:41+08:00`

Revised `2026-10-24T21:05:15Z`: corrected the ranking baseline, scanned
offsets 2-12, and selected offset 8.

## Hypothesis

Public controlled harness experiments place the main remaining failure at the
first few decisions of a level: stuck and successful runs often diverge early
and the stuck run may already have tried the decisive action type before its
goal interpretation becomes visibly unproductive.

After eight level-1 actions, one compact two-hypothesis fork may therefore
change completion probability more cheaply than another late stagnation rule.
If the chosen probe is a no-op or changes HUD pixels only, exactly one
contradiction retry is allowed.

This is a score hypothesis. A higher probe-ranking rate or lower action count
does not promote the candidate by itself.

## Candidate

- Directory:
  `kaggle_kernels/candidate_duck_memory_early_fork/`
- Global switch: `ARC3_HYPOTHESIS_PROBE=1`
- Matched H14 control: `ARC3_HP_EARLY_FORK=0`
- Early-fork treatment: `ARC3_HP_EARLY_FORK=1`
- Exact memory control: `ARC3_HYPOTHESIS_PROBE=0`

The new branch preserves the frozen model, serving stack, memory layer,
scheduler, concurrency, context policy, click/control operators, and existing
recovery checkpoints.

Only one initial early fork is allowed, on level 1 after eight actions. A second
call is allowed only when the first probe returns `noop` or `border_only`.
Both calls consume the existing two-probe-per-level budget.

## Offline evidence

Successful-route ranking audit:

| Actions before fork | Checkpoints | Current rank-1 | Ranked fork | Delta |
|---:|---:|---:|---:|---:|
| 4 | 172 | 0.250 | 0.320 | +0.070 |
| 8 | 153 | 0.209 | 0.379 | +0.170 |

Game-cluster bootstrap lower bounds for the rank-1 delta are `+1.7` points at
offset 4 and `+8.1` points at offset 8. Offset 8 is selected.
Corrected full scan:
`research/ARC3_EARLY_FORK_OFFSET_SUMMARY.md`.

Native Skyfall engine at offset 8:

- `9/16` rank-1 probes reached the verified canonical next state (`0.5625`);
- zero counterfactual execution errors.

Public Tufa 25 x 20 calibration:

- offset 8 triggers `486/500` runs (`0.972` per run);
- `248/486` triggered runs did not complete level 1;
- in the 25 pass-0 event streams, action 8 was no-op/HUD-only in `5/24`
  runs (`20.8%`);
- those retryable cases split `1` completed and `4` failed level 1, so retry
  timing is bounded but not shown to be outcome-specific.

The offline evidence selects timing, operator exposure, and a contradiction
gate. It does not estimate hidden RHAE and does not establish extra completion.

## Pre-registered A/B

Primary:

- paired mean RHAE on the fixed `stable_screen` panel;
- net completed levels;
- level-1 coverage.

Treatment:

- same notebook for both arms;
- `ARC3_HYPOTHESIS_PROBE=1`;
- control `ARC3_HP_EARLY_FORK=0`;
- treatment `ARC3_HP_EARLY_FORK=1`;
- four paired passes for screening;
- eight paired passes before finalist status.

Promotion:

- at least `+1.0` mean paired RHAE;
- at least `+2` net completed levels;
- no level-1 coverage regression;
- game-cluster paired bootstrap 95% lower bound above zero;
- zero timeout, schema, artifact, or first-action regressions;
- at most two early-fork calls per game.

Kill:

- any level-1 coverage regression;
- any game loses two or more levels;
- gain depends on one game or one pass;
- fewer than 90% of scheduled early forks reach an action call;
- more than 5% checkpoint batch-contract blocks;
- no completion gain after four passes.

## Local gate

- Full suite: `198/198` tests pass.
- Static readiness: `86/86` checks pass.
- Candidate notebook SHA-256:
  `b60a7059a84650fe368700ef4574412d4ade280dae68ac10fe7ed8905095b7b3`.
- Early-fork module SHA-256:
  `e1e1bd3dcaf5c8fc22de7438937a8add7e96cc4c5a32e47aca41022d15a174e5`.

No remote dev or competition submission has been performed.
