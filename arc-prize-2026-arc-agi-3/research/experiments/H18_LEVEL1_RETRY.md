# H18: One-Shot Level-1 Reset Retry

Registered:

- UTC: `2026-10-24T20:42:00Z`
- UTC+8: `2026-10-25T04:42:00+08:00`

Revised `2026-10-24T21:05:15Z`: scanned thresholds 100-200, selected 140, and
added nested leave-one-game-out selection plus runtime RESET verification.

Corrected `2026-10-25T09:02:27Z`: separated the legacy full-attempt proxy from
a reachability-corrected proxy. The correction is recorded below and does not
rewrite the original observation.

## Hypothesis

Per-game outcomes are highly variable and early goal lock-in is the main
failure mode. If level 1 consumes 140 actions without completion, one forced
RESET can turn that attempt into a fresh board interpretation. The controller
keeps the failed goal as an explicit counterexample but does not reset the
whole game or create a second retry.

## Candidate

- Directory:
  `kaggle_kernels/candidate_duck_memory_level1_retry/`
- Global switch: `ARC3_HYPOTHESIS_PROBE=1`
- Retry control: `ARC3_HP_LEVEL1_RETRY=0`
- Retry treatment: `ARC3_HP_LEVEL1_RETRY=1`
- Retry threshold: `140` level-1 actions
- Forced action: exactly one `RESET`
- Maximum retries per game: `1`

The early-fork branch is present but disabled by default. Existing H14
context/no-progress probes and action-effect operators remain active.

## Retry proxy

Public Tufa 25 x 20 calibration:

| First-attempt budget | One attempt | Two independent attempts | Gain | Relative |
|---:|---:|---:|---:|---:|
| 50 | 9.10 | 11.69 | +2.59 | +28.5% |
| 75 | 10.65 | 13.49 | +2.84 | +26.6% |
| 100 | 11.60 | 14.64 | +3.04 | +26.2% |
| 140 | 12.40 | 15.35 | +2.96 | +23.8% |

For budget 140:

- game-level bootstrap lower bound for the coverage gain: `+0.09`;
- level-1 score proxy including RESET and second-attempt action cost:
  `35.442 -> 35.834` (`+0.392`);
- per-game score-proxy outcomes: `20` wins, `0` losses, `5` ties;
- successful level-1 passes occurring after the reset threshold: `4/500`;
- the coverage proxy excludes reset cost; the separate score proxy includes
  both RESET and second-attempt action cost.

Leave-one-game-out threshold selection chooses 140 in `24/25` folds and 120 in
one fold. The held-out mean score delta is `+0.383`, with `19` wins, `1` loss,
and `5` ties, so the 140 choice is not driven by one game.

A third independent attempt remained marginal in the threshold scan while
adding another reset and extra actions. That marginal gain is rejected; one
retry is the maximum.

This is an independent-pass proxy. A same-context RESET is not an independent
attempt, so the number is mechanism-selection evidence, not hidden score.

### Reachability correction

The original proxy counted every failed first run as eligible for a second
attempt. In the recorded public runs, only `131/500` actually reach action 140
while still on level 1. Restricting RESET to those reachable runs gives:

- expected level-1 coverage gain: `+1.37` games;
- level-score proxy delta: `+0.157`;
- game-cluster bootstrap lower bound: `+0.073`;
- per-game W/L/T: `14/1/10`;
- threshold 170 is the lower-risk alternative: `+0.080`, `14/0/11`, and two
  late-success exposures.

The original `+0.392` remains the full-attempt comparison but is not an
achievable-score estimate. The current audit also found no promotable
conditional retry gate. See `research/ARC3_LEVEL1_RETRY_AUDIT.md` and
`research/ARC3_CONDITIONAL_RETRY_AUDIT_20261025.md`.

Native-engine RESET semantics:

- after up to `100` level-1 route actions, `25/25` public games restore the
  exact visible initial frame through RESET;
- `25/25` remain on the same level;
- zero engine errors;
- hidden-game transfer still requires remote A/B.

Runtime safeguards:

- the level-start visible frame hash is recorded;
- the first frame after RESET is compared automatically;
- restore/mismatch counts are written into per-game metrics;
- the failed goal is injected exactly once on the first normal turn after
  RESET as an explicit counterexample.

## Promotion protocol

Primary:

- paired mean RHAE;
- net completed levels;
- level-1 coverage.

Promotion:

- at least `+1.0` mean RHAE;
- at least `+2` net completed levels;
- higher level-1 coverage;
- game-cluster paired bootstrap lower bound above zero;
- no game loses two or more levels;
- fewer than `5%` of retry checkpoints blocked before RESET;
- no timeout, artifact, or first-action regression.

Early kill:

- RESET contract does not install or cannot execute;
- retry checkpoint is blocked repeatedly;
- level-1 coverage does not improve in the first two-hour checkpoint;
- successful level-1 games are reset and then fail at a higher rate;
- gain depends on one game or one pass.

## Local gate

- Full suite: `198/198` tests pass.
- Static readiness: `95/95` checks pass.
- Notebook SHA-256:
  `3949d6926bf61d377f7133120923a13c180627479c49c708d2a6b592ac0fa77d`.
- Retry module SHA-256:
  `5d69f5178fa13789677409375c39db95eb48dbce24a2e7d7b5f78dd8d8c88999`.
No remote dev or competition submission has been performed.
