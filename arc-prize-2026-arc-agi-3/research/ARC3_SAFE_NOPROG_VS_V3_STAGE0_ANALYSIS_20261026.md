# ARC3 Safe No-Progress vs V3 Stage-0 Analysis

Recorded:

- UTC: `2026-10-25T20:08:11Z`
- UTC+8: `2026-10-26T04:08:11+08:00`

## Decision

The safe no-progress-profile matched Stage-0 passed. The treatment was accepted
for the one daily competition-scoring submission.

- control: `arc3-nonregressive-v3-control` version 4;
- treatment: `arc3-nonregressive-memory-composite` version 3;
- panel: `dev_default_10`, one pass per arm;
- submission ref: `57641741`;
- status at receipt: `PENDING`;
- final status: `COMPLETE`;
- public score, reported by the user: `27.83`.

The user owns online score observation. The agent does not poll the active
submission.

## Gate result

All pre-registered checks passed:

- 10/10 games present on both arms;
- no invalid or failed game state;
- no level-1 coverage regression;
- no game lost two levels;
- profiles and settings matched;
- both circuit breakers were installed and untriggered;
- all 10 safe telemetry files were present;
- staged-retry telemetry schema was valid.

## Aggregate result

| Metric | V3 | Safe no-progress | Delta |
|---|---:|---:|---:|
| Mean RHAE | 49.808 | 54.721 | **+4.913** |
| Completed levels | 47 | 51 | +4 |
| Maximum per-game level loss | 0 | 1 | -1 |
| Wins / ties / losses | - | 3 / 3 / 4 | - |

Paired bootstrap 95% CI: `[-7.545, +19.582]`. This is a one-pass safety result,
not a score non-inferiority decision.

## Per-game result

| Game | V3 RHAE | Safe RHAE | Delta | V3 levels | Safe levels |
|---|---:|---:|---:|---:|---:|
| ar25 | 25.502 | 41.667 | +16.165 | 4 | 5 |
| ft09 | 100.000 | 100.000 | 0.000 | 6 | 6 |
| lp85 | 41.667 | 37.217 | -4.450 | 5 | 5 |
| r11l | 71.429 | 47.619 | -23.810 | 5 | 4 |
| re86 | 41.667 | 27.208 | -14.458 | 5 | 4 |
| sb26 | 100.000 | 92.136 | -7.864 | 8 | 8 |
| sc25 | 47.619 | 47.619 | 0.000 | 4 | 4 |
| tr87 | 22.588 | 71.429 | +48.841 | 3 | 5 |
| tu93 | 11.963 | 46.667 | +34.704 | 3 | 6 |
| vc33 | 35.714 | 35.714 | 0.000 | 4 | 4 |

## What the fix established

The previous `ft09` failure was caused by the generic 50-action no-progress
interruption. With that interruption disabled:

- generic no-progress triggers across all 10 games: `0`;
- `ft09` restored from `2/6` to `6/6`;
- `ft09` RHAE restored to `100.0`;
- no over-sized batches were blocked by the no-progress probe;
- the staged level-1 retry remains available but was not eligible because no
  game reached 120 level-1 actions.

## Remaining evidence limits

- All games have only one pass per arm.
- The aggregate CI crosses zero.
- `r11l` and `re86` each lost one level.
- `sb26` still completed `8/8` but scored below V3 due to action efficiency.
- Hidden competition execution can differ in model nondeterminism, scheduling,
  runtime pressure, and game allocation.

## Post-score update

The completed hidden run scored `27.83`. This is `-2.40` versus the earlier
memory-v3 submission `30.23`, but it is only about `0.61` repeated-family
standard deviations and does not isolate the safe-profile changes. It is also
`+2.05` versus the earlier D-prime submission.

The local `+4.913` RHAE delta did not transfer as a hidden-score gain. That
reinforces the existing claim boundary: Stage-0 checks execution safety and
catastrophic level loss, not expected hidden RHAE. A later promotion decision
requires multiple matched passes.

Full analysis: `research/SUBMISSION_57641741_ANALYSIS.md`.

## Artifacts

- report: `research/ARC3_NONREGRESSIVE_STAGE0_REPORT.json`;
- control: `remote_outputs/v3_control_noprog_match_v4/`;
- treatment: `remote_outputs/safe_noprog_stage0_v3/`;
- receipt: `research/submission_receipt_57641741.json`.
- post-score analysis: `research/SUBMISSION_57641741_ANALYSIS.md`.
