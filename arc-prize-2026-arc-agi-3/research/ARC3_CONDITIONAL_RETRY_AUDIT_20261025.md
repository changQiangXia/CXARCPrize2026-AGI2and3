# ARC-AGI-3 Conditional Level-1 Retry Audit

Created: `2026-10-25T09:30:14.914637+00:00`

Conditional retry evidence is exploratory. Action history is available for all runs, while visible no-op/HUD effects are available only for pass-0 runs that reach action 140 on level 1. A same-context RESET is not the independent second pass used in the score proxy. This pass-0-only audit is superseded by exact first-level replay in research/ARC3_EXACT_CONDITIONAL_RETRY_AUDIT_20261025.md.

## Unconditional 140-action reference

- Reachable score delta: `+0.157`
- Game-bootstrap lower bound: `+0.073`
- W/L/T: `14/1/10`
- Triggerable runs: `131`; retried: `131`

## Action-history gates

| Gate | Delta | Lower | W/L/T | Gated/triggers | Late successes retained | Failures retained |
|---|---:|---:|---:|---:|---:|---:|
| `unique20<=0.4` | +0.149 | +0.066 | 14/1/10 | 126/131 | 0 | 5 |
| `repeat20>=0.4` | +0.131 | +0.049 | 13/1/11 | 105/131 | 0 | 26 |
| `repeat40>=0.4` | +0.129 | +0.046 | 13/1/11 | 105/131 | 0 | 26 |
| `unique20<=0.3` | +0.128 | +0.051 | 12/1/12 | 117/131 | 0 | 14 |
| `repeat40>=0.5` | +0.126 | +0.043 | 13/1/11 | 101/131 | 0 | 30 |
| `longest20>=5` | +0.126 | +0.043 | 11/1/13 | 97/131 | 0 | 34 |
| `repeat20>=0.5` | +0.124 | +0.041 | 12/1/12 | 98/131 | 0 | 33 |
| `repeat20>=0.6` | +0.104 | +0.030 | 11/1/13 | 88/131 | 0 | 43 |
| `repeat40>=0.6` | +0.099 | +0.032 | 12/1/12 | 84/131 | 0 | 47 |
| `unique20<=0.25` | +0.099 | +0.037 | 12/1/12 | 105/131 | 0 | 26 |
| `zero_token20>=0.8` | +0.087 | +0.030 | 12/1/12 | 81/131 | 0 | 50 |
| `longest20>=8` | +0.082 | +0.024 | 11/1/13 | 67/131 | 0 | 64 |
| `repeat20>=0.7` | +0.080 | +0.017 | 8/1/16 | 70/131 | 0 | 61 |
| `unique20<=0.2` | +0.080 | +0.020 | 11/1/13 | 82/131 | 1 | 48 |
| `zero_token20>=0.85` | +0.064 | +0.015 | 11/1/13 | 63/131 | 0 | 68 |
| `repeat40>=0.7` | +0.064 | +0.012 | 9/1/15 | 66/131 | 0 | 65 |
| `zero_token20>=0.9` | +0.055 | +0.008 | 10/1/14 | 46/131 | 1 | 84 |
| `longest20>=10` | +0.052 | +0.015 | 11/0/14 | 41/131 | 3 | 87 |
| `repeat40>=0.8` | +0.052 | +0.005 | 8/1/16 | 49/131 | 1 | 81 |
| `unique20<=0.15` | +0.051 | +0.003 | 7/1/17 | 52/131 | 1 | 78 |
| `repeat20>=0.8` | +0.038 | +0.000 | 7/1/17 | 38/131 | 1 | 92 |
| `longest20>=12` | +0.034 | +0.003 | 7/0/18 | 28/131 | 3 | 100 |
| `unique20<=0.1` | +0.028 | +0.003 | 6/0/19 | 21/131 | 3 | 107 |
| `repeat20>=0.9` | +0.023 | +0.001 | 5/0/20 | 15/131 | 4 | 112 |

## Visible-effect gates

These gates use pass-0 boards only. Their game-level results are reported for diagnosis, not promotion, because most games do not have a visible checkpoint at action 140.

Observable pass-0 checkpoint games: `5/25`.

| Gate | Delta | Lower | W/L/T | Extrapolated gated/triggers |
|---|---:|---:|---:|---:|
| `noop_hud20>=0.3` | +0.045 | +0.000 | 3/0/22 | 53/131 |
| `noop_hud20>=0.4` | +0.045 | +0.000 | 3/0/22 | 53/131 |
| `noop_hud40>=0.3` | +0.045 | +0.000 | 3/0/22 | 53/131 |
| `noop_hud20>=0.5` | +0.040 | +0.000 | 2/0/23 | 29/131 |
| `noop_hud40>=0.4` | +0.040 | +0.000 | 2/0/23 | 42/131 |
| `effective_change20<=0.5` | +0.040 | +0.000 | 2/0/23 | 29/131 |
| `noop_hud20>=0.6` | +0.003 | +0.000 | 1/0/24 | 15/131 |
| `noop_hud40>=0.5` | +0.003 | +0.000 | 1/0/24 | 28/131 |
| `effective_change20<=0.2` | +0.003 | +0.000 | 1/0/24 | 15/131 |
| `effective_change20<=0.4` | +0.003 | +0.000 | 1/0/24 | 15/131 |

## Observable checkpoint features

| Game | No-op/HUD 20 | No-op/HUD 40 | Effective 20 | Cycle depth |
|---|---:|---:|---:|---:|
| `m0r0` | 1.00 | 0.68 | 0.00 | 23 |
| `sc25` | 0.40 | 0.38 | 0.60 | 0 |
| `sk48` | 0.50 | 0.42 | 0.50 | 0 |
| `tr87` | 0.00 | 0.00 | 1.00 | 0 |
| `wa30` | 0.45 | 0.57 | 0.55 | 1 |

## Decision

Historical pass-0-only audit. No action-history gate improved the reachable score proxy. Visible-effect gates cover only five pass-0 games that reach the checkpoint, too little support to replace the stronger multi-pass unconditional proxy. Retain unconditional 140 as the controlled P0. The exact-replay follow-up subsequently evaluated checkpoint effects for all 500 runs and reached the same no-gate decision.

No conditional gate is added to the current candidate. The next trace collection should record, for every run that reaches the threshold: recent no-op/HUD ratio, recent effective-change ratio, cycle depth, next-level transition, and post-RESET outcome.
