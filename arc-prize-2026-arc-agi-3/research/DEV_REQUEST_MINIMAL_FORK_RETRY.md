# ARC3 Minimal Fork/Retry Dev Request

Status: local-ready; remote request not authorized.

## Question

Do the level-1 early fork and one-shot retry improve complete-game RHAE over
the scored memory base, and can fork/retry be distinguished from the existing
probe and RESET-exposure surfaces?

## Shared candidate

`kaggle_kernels/candidate_duck_memory_fork_retry_minimal/`

All arms use the same model, serving stack, games, passes, scheduler, memory,
time budget, and notebook.

Runnable local kernels are under:

`kaggle_kernels/arc3_minimal_fork_retry_arms/`

The five unique arms are `memory_control`, `probe_reset_control`,
`fork_only`, `retry_only`, and `combined_stack`. Stage 1 and Stage 2 reuse the
same arm definitions rather than duplicating equivalent kernels. Static
matrix readiness is recorded in
`research/ARC3_MINIMAL_FORK_RETRY_ARMS_READINESS.json`; it verifies unchanged
non-activation cells, direct environment assignments, and exact per-arm
`ProbeConfig` resolution.

The pre-registered execution plan is
`research/experiments/plans/minimal_fork_retry_stage1_to_stage3.json`. Results,
including rejected arms, must be entered in
`research/experiments/MINIMAL_FORK_RETRY_ARMS_LEDGER.json` without changing
the arm definitions after observing remote output.

## Stage 1: three-arm screening

Stage 1 measures the whole candidate before paying for the full factorial.

| Arm | `ARC3_HYPOTHESIS_PROBE` | `EXPOSE_RESET` | Fork | Retry |
|---|---:|---:|---:|---:|
| exact memory control | `0` | `0` | `0` | `0` |
| probe + RESET exposure control | `1` | `1` | `0` | `0` |
| retry only | `1` | `1` | `0` | `1` |

Comparisons:

- exact memory control vs probe/exposure control: H14 plus RESET exposure;
- probe/exposure control vs retry only: incremental level-1 retry;
- exact memory control vs retry only: retry-first candidate effect.

## Stage 2: fork/retry 2x2

Run only if retry-only survives Stage 1. Hold
`ARC3_HYPOTHESIS_PROBE=1` and `EXPOSE_RESET=1` fixed.

| Arm | `ARC3_HP_EARLY_FORK` | `ARC3_HP_LEVEL1_RETRY` |
|---|---:|---:|
| probe/exposure control | `0` | `0` |
| fork only | `1` | `0` |
| retry only | `0` | `1` |
| stack | `1` | `1` |

Do not compare a retry arm at `EXPOSE_RESET=0`; forced RESET is not available
under that mode.

## Stage 3: serious finalist confirmation

Run only after Stage 2 produces a finalist. Hold the same model, panel,
scheduler, memory, serving stack, and time budget fixed, then run eight passes
per arm for:

- probe/exposure control;
- retry-only finalist;
- combined fork/retry finalist.

Select the combined arm over retry-only only when the fork adds a positive
paired score delta against retry-only and all safety gates still pass.
Otherwise, retain retry-only.

## Required telemetry

- level-1 actions before fork;
- fork trigger, selected probe, and post-probe effect;
- early-fork contradiction retry count;
- 140-action retry trigger and RESET execution status;
- post-reset level-1 continuation;
- levels completed and full-game RHAE;
- level-1 coverage;
- actions/tokens per completed level;
- first-action, timeout, artifact, and scheduler status.

## Promotion gate

- paired mean RHAE at least `+1.0`; the score gate is mandatory;
- at least two additional completed levels are supporting evidence, not an
  alternate route around the score gate;
- no game losing two or more levels;
- no level-1 coverage regression;
- game-cluster bootstrap lower bound above zero for a serious finalist;
- no timeout or artifact regression;
- all retry actions satisfy the one-action RESET contract.

For the four-pass, nine-game `stable_screen`, the public same-code calibration
estimates a `2.4%` score-gate false-positive rate. Power is approximately `48.1%`
for a true uniform `+1.0` effect and `83.6%` for `+2.0`. Thus `+1.0` is a
promotion margin, not an 80%-power MDE. Do not relax it after a near miss.
The completed-level gate alone has a `4.6%` same-code false-positive rate;
combining score and levels as equal OR entries raises it to `5.8%`.

## Early kill

- fork triggers but produces no candidate-set or completion signal;
- retry contract blocks or resets after a successful level;
- probe/exposure control alone explains the full gain;
- gain depends on one game or one pass;
- artifact, first-action, timeout, or scheduler regression.

Push, remote dev, and submission each require explicit user approval.
