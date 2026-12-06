# ARC3 Safe vs V3 Stage-0 Analysis

Recorded:

- UTC: `2026-10-25T17:23:36Z`
- UTC+8: `2026-10-26T01:23:36+08:00`

## Decision

Stage-0 failed on
`no_game_lost_two_levels`. The safe profile is not promoted and must not
advance to the eight-pass gate without a separately approved repeat.

Gate report:

`research/ARC3_SAFE_VS_V3_STAGE0_REPORT_20261026.json`

## Runs

- control: `intoxicatinglips/arc3-nonregressive-v3-control`, version 2;
- treatment: `intoxicatinglips/arc3-nonregressive-memory-composite`, version 1;
- panel: `dev_default_10`;
- one pass per arm.

Both runs started normally, completed all 10 games, and had valid clean
terminal states. Profiles and circuit breakers matched and were not triggered.
All 10 per-game hypothesis and episodic telemetry files were present.

## Aggregate result

| Metric | V3 | Safe | Delta |
|---|---:|---:|---:|
| Mean RHAE | 46.594 | 43.521 | -3.073 |
| Median RHAE | 42.124 | 38.690 | -3.434 |
| Completed levels | 46 | 44 | -2 |
| Wins | 1 | 1 | 0 |
| Actions | 1460 | 1443 | -17 |
| Tokens | 871292 | 907611 | +36319 |
| Completed-level ceiling | 47.167 | 44.841 | -2.325 |
| Efficiency loss | 0.572 | 1.320 | +0.748 |

The paired bootstrap interval is wide:
`[-23.492, +17.431]`.

The level-1 coverage gate passed. Staged retry was not eligible in any game:
all level-1 action counts were `5-26`, below 120. Its zero execution count is
therefore not a failure and staged-retry behavior was not exercised.

## Per-game result

| Game | V3 RHAE | Safe RHAE | Score delta | Levels |
|---|---:|---:|---:|---:|
| ar25 | 58.33 | 41.67 | -16.67 | `6 -> 5` |
| ft09 | 42.58 | 100.00 | +57.42 | `4 -> 6` |
| lp85 | 41.67 | 58.33 | +16.67 | `5 -> 6` |
| r11l | 28.57 | 4.76 | -23.81 | `3 -> 1` |
| re86 | 41.67 | 23.26 | -18.41 | `5 -> 4` |
| sb26 | 100.00 | 19.10 | -80.90 | `8 -> 4` |
| sc25 | 47.62 | 47.62 | 0.00 | `4 -> 4` |
| tr87 | 71.43 | 71.43 | 0.00 | `5 -> 5` |
| tu93 | 13.33 | 33.33 | +20.00 | `3 -> 5` |
| vc33 | 20.74 | 35.71 | +14.97 | `3 -> 4` |

Score outcomes: 4 wins, 2 ties, 4 losses.

The mean delta excluding `sb26` is `+5.574`. The aggregate negative result is
therefore dominated by one catastrophic `sb26` regression. This does not
override the pre-registered safety gate, but it materially changes the likely
next diagnostic.

## Mechanism observations

- Both `sb26` and `r11l` lost at least two levels.
- `sb26` had two context-drain hypothesis checkpoints but captured no compact
  checkpoint text. It fell from `8/8` to `4/8`.
- `r11l` reached only `1/6` in 21 actions while still consuming about 1,500
  wall-clock seconds and 102,297 tokens, about 4,871 tokens per action.
- `re86` used 357 actions versus 249 for V3, so its loss was not a
  too-few-actions effect.
- Episodic memory accepted zero facts across all games; runtime phase guards
  blocked nothing; optional-tool risk control observed no calibrated tool
  calls.
- No game had a crashed, failed, error, or exception terminal state.

The currently observed safe delta is mostly a level-coverage effect. Action
count alone does not explain the regressions, although the extremely high
token-per-action cost on `r11l` consumed the fixed wall-clock budget.

## Disposition

- Do not submit safe.
- Do not run the eight-pass confirmation.
- Keep V3 as the current healthy baseline.
- A repeat would be a new dev decision because one-pass variance is large and
  the lower confidence bound is unresolved.

## Safe-rule-only follow-up

The next local candidate does not special-case `sb26`. It removes the general
amplifiers observed in this trace:

- solved-level memory keeps rules but not action transcripts or reasoning;
- episodic prompt injection is disabled;
- context-drain forced-one-action checkpoints are disabled;
- safe retains the action prior, staged retry, runtime/phase guards, and tool
  risk control.

Readiness:

- `research/ARC3_NONREGRESSIVE_STAGE0_READINESS.json`
- `research/experiments/plans/composite_safe_ruleonly_stage0.json`
- `research/DEV_REQUEST_SAFE_RULEONLY_20261026.md`
