# ARC3 Safe Rule-Only vs V3 Stage-0 Analysis

Recorded:

- UTC: `2026-10-25T18:47:30Z`
- UTC+8: `2026-10-26T02:47:30+08:00`

## Decision

The `sb26` regression is fixed. Safe-rule-only also improves the aggregate,
but Stage-0 still fails the pre-registered `no_game_lost_two_levels` gate on
`ft09`. The candidate is not promoted and must not be submitted.

Report:

`research/ARC3_SAFE_RULEONLY_VS_V3_STAGE0_REPORT_20261026.json`

## Runs

- control: `intoxicatinglips/arc3-nonregressive-v3-control`, version 3;
- treatment: `intoxicatinglips/arc3-nonregressive-memory-composite`, version 2;
- panel: `dev_default_10`, one pass per arm.

All 10 games completed with clean terminal states. Profiles and circuit
breakers were valid and untriggered. All enabled per-game telemetry was
present.

## Aggregate result

| Metric | V3 | Safe rule-only | Delta |
|---|---:|---:|---:|
| Mean RHAE | 35.256 | 41.495 | **+6.239** |
| Median RHAE | 34.382 | 41.667 | +7.284 |
| Completed levels | 41 | 43 | +2 |
| Wins | 1 | 1 | 0 |
| Actions | 1523 | 1367 | -156 |
| Tokens | 861767 | 872766 | +10999 |

Paired bootstrap 95% CI:
`[-4.585, +15.219]`.

The level-1 coverage gate passed. Staged retry was not eligible in any game.

## Per-game result

| Game | V3 | Safe rule-only | Delta | Levels |
|---|---:|---:|---:|---:|
| ar25 | 40.99 | 41.67 | +0.68 | `5 -> 5` |
| ft09 | 47.62 | 14.29 | **-33.33** | **`4 -> 2`** |
| lp85 | 41.67 | 41.67 | 0.00 | `5 -> 5` |
| r11l | 4.76 | 4.76 | 0.00 | `1 -> 1` |
| re86 | 27.78 | 41.67 | +13.89 | `4 -> 5` |
| sb26 | 82.22 | 93.92 | +11.70 | `8 -> 8` |
| sc25 | 15.54 | 47.62 | +32.08 | `3 -> 4` |
| tr87 | 59.90 | 71.43 | +11.53 | `5 -> 5` |
| tu93 | 11.07 | 22.22 | +11.15 | `3 -> 4` |
| vc33 | 21.02 | 35.71 | +14.69 | `3 -> 4` |

Outcomes: seven gains, two ties, one loss.

## SB26 fix

Safe-rule-only:

- completed `sb26` 8/8;
- scored `93.92` versus V3 `82.22`;
- used 164 actions versus V3 180 and safe-v1 122 without completion;
- triggered no context-drain checkpoint;
- injected compact rules only, without action histories or reasoning.

The previous failure mechanism is therefore removed for this run.

## Remaining failure

`ft09` fell from 4/6 to 2/6. Safe spent 65 actions on level 3 and never
advanced. Its no-progress probe triggered once, captured no checkpoint, and
blocked three over-sized batch calls. This is now the only hard Stage-0
failure.

The next candidate should not be another broad rebuild. If pursued, disable
the generic no-progress probe while retaining the staged level-1 retry, then
repeat the matched safety screen under a new approval.

## Disposition

- Do not submit safe-rule-only.
- Do not advance to the eight-pass gate.
- Preserve the rule-only memory fix.
- Keep V3 as the healthy baseline.
