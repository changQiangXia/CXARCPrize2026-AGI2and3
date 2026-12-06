# H19: Early Goal Fork plus One-Shot Level-1 Retry

Registered:

- UTC: `2026-10-24T20:47:00Z`
- UTC+8: `2026-10-25T04:47:00+08:00`

Revised `2026-10-24T21:05:15Z`: moved the fork to action 8, moved retry to
action 140, and added visible-RESET and failed-goal follow-up telemetry.

Corrected `2026-10-25T09:02:27Z`: the retry evidence below is the legacy
full-attempt proxy. The reachability-corrected figures are recorded after it
and are the current decision evidence.

## Hypothesis

The two surviving mechanisms target complementary parts of the score:

- the level-1 goal fork starts at action 8 and changes the first interpreted
  goal before lock-in;
- the level-1 retry starts at action 140 and gives a failed first attempt one
  fresh visible board attempt.

The retry is outside the ordinary probe budget, so early-fork and 50-action
checkpoints cannot suppress it. It remains one-shot.

After RESET, the first normal turn receives one compact counterexample block
containing the failed goal and alternative. Runtime artifacts also compare the
post-RESET frame against the recorded level-start hash.

## Candidate

- Directory:
  `kaggle_kernels/candidate_duck_memory_fork_retry_stack/`
- Global switch: `ARC3_HYPOTHESIS_PROBE=1`
- Fork: `ARC3_HP_EARLY_FORK=0/1`
- Retry: `ARC3_HP_LEVEL1_RETRY=0/1`
- Retry action: `EXPOSE_RESET=1`

## Local evidence

Early fork:

| Offset | Checkpoints | Current rank-1 | Fork rank-1 |
|---:|---:|---:|---:|
| 4 | 172 | 0.250 | 0.320 |
| 8 | 153 | 0.209 | 0.379 |

The corrected bootstrap lower bound is `+1.7` points at offset 4 and `+8.1`
points at offset 8; offset 8 is selected.

Retry proxy at budget 140:

- level-1 expected coverage `12.40 -> 15.355` (`+2.955`, `+23.8%`);
- level-score proxy including RESET cost `35.442 -> 35.834`;
- score-proxy outcomes `20` wins, `0` losses, `5` ties;
- only `4/500` level-1 successes occur after the reset threshold;
- native engine RESET restores the exact initial frame in `25/25` public
  games after up to 100 level-1 route actions.

Reachability-corrected retry proxy at action 140:

- only `131/500` public runs reach the checkpoint;
- expected level-1 coverage gain `+1.37` games;
- level-score proxy delta `+0.157`, game-cluster lower bound `+0.073`;
- W/L/T `14/1/10`;
- action-history conditional gates did not improve the proxy, and visible
  effects were available at the checkpoint for only five pass-0 games.

The original `+2.955` coverage and `20/0/5` score-proxy result remain above as
legacy full-attempt evidence, not an achievable-score estimate. See
`research/ARC3_CONDITIONAL_RETRY_AUDIT_20261025.md`.

The combination has no direct end-to-end model result. The two proxies are
independent mechanism-selection evidence, not an additive score estimate.

## Factorial protocol

| Arm | Fork | Retry |
|---|---:|---:|
| Base | 0 | 0 |
| Fork | 1 | 0 |
| Retry | 0 | 1 |
| Stack | 1 | 1 |

Four paired passes per arm for screening. Promote only with:

- at least `+1.0` mean paired RHAE;
- at least `+2` net completed levels;
- higher level-1 coverage;
- no game losing two or more levels;
- game-cluster paired bootstrap lower bound above zero;
- at least `95%` retry RESET acceptance;
- no retry on a successfully completed level;
- zero timeout, first-action, artifact, or tool-schema regressions.

Kill immediately if:

- early fork and retry both appear in status but retry does not trigger;
- retry triggers more than once or on level 2+;
- successful level-1 games are reset;
- level-1 coverage does not improve at the first two-hour checkpoint;
- one game or one pass drives the gain;
- token/action overhead is large without completion gain.

## Local gate

- Full suite: `198/198` tests pass.
- Static readiness: `99/99` checks pass.
- Notebook SHA-256:
  `0945f41ad74fa1a9a2e3c45ec22b22d030f12447b6eda7e16c69cab358bc2453`.
- Retry module SHA-256:
  `5d69f5178fa13789677409375c39db95eb48dbce24a2e7d7b5f78dd8d8c88999`.

No remote dev or competition submission has been performed.
