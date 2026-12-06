# ARC-AGI-3 Exact Conditional Retry Audit

Created: `2026-10-25T09:29:36.785832+00:00`

All 500 first-level histories were replayed through the official public engines, so checkpoint effects are exact for the public runs. A same-context RESET is still represented with independent passes, so this remains an offline score proxy.

## Unconditional reference

- Delta: `+0.157`
- Lower bound: `+0.073`
- W/L/T: `14/1/10`
- Triggerable runs: `131`
- Late successes retained: `0`

## Exact checkpoint gates

| Gate | Delta | Lower | W/L/T | Gated/triggers | Late successes retained | Failures retained |
|---|---:|---:|---:|---:|---:|---:|
| `unconditional` | +0.157 | +0.073 | 14/1/10 | 131/131 | 0 | 0 |
| `noop_hud20>=0.3` | +0.085 | +0.031 | 13/0/12 | 51/131 | 4 | 76 |
| `noop_hud40>=0.3` | +0.079 | +0.022 | 11/1/13 | 51/131 | 3 | 77 |
| `noop_hud20>=0.4` | +0.072 | +0.025 | 12/0/13 | 43/131 | 4 | 84 |
| `noop_hud40>=0.4` | +0.064 | +0.020 | 11/0/14 | 39/131 | 4 | 88 |
| `noop_hud20>=0.5` | +0.052 | +0.015 | 9/0/16 | 33/131 | 4 | 94 |
| `noop_hud20>=0.5_or_cycle>=3` | +0.049 | +0.011 | 9/1/15 | 37/131 | 3 | 91 |
| `noop_hud40>=0.5` | +0.037 | +0.014 | 9/0/16 | 25/131 | 4 | 102 |
| `unique_state20<=0.4` | +0.030 | +0.011 | 9/0/16 | 24/131 | 4 | 103 |
| `cycle_depth>=5` | +0.016 | +0.004 | 6/0/19 | 14/131 | 4 | 113 |
| `cycle_depth>=8` | +0.016 | +0.004 | 6/0/19 | 13/131 | 4 | 114 |
| `noop_hud20>=0.6` | +0.014 | +0.003 | 5/0/20 | 16/131 | 4 | 111 |
| `effective_change20<=0.4` | +0.014 | +0.003 | 5/0/20 | 16/131 | 4 | 111 |
| `cycle_depth>=3` | +0.012 | -0.000 | 6/1/18 | 17/131 | 3 | 111 |
| `noop_hud40>=0.6` | +0.012 | +0.001 | 4/0/21 | 13/131 | 4 | 114 |
| `unique_state20<=0.3` | +0.011 | +0.000 | 4/0/21 | 14/131 | 4 | 113 |
| `noop_hud20>=0.7` | +0.007 | +0.000 | 2/0/23 | 10/131 | 4 | 117 |
| `unique_state20<=0.2` | +0.007 | +0.000 | 2/0/23 | 10/131 | 4 | 117 |
| `effective_change20<=0.3` | +0.007 | +0.000 | 2/0/23 | 10/131 | 4 | 117 |
| `cycle_depth>=12` | +0.004 | +0.000 | 3/0/22 | 8/131 | 4 | 119 |
| `noop_hud40>=0.7` | +0.004 | +0.000 | 2/0/23 | 7/131 | 4 | 120 |
| `noop_hud20>=0.8` | +0.004 | +0.000 | 2/0/23 | 7/131 | 4 | 120 |
| `effective_change20<=0.1` | +0.004 | +0.000 | 2/0/23 | 7/131 | 4 | 120 |
| `effective_change20<=0.2` | +0.004 | +0.000 | 2/0/23 | 7/131 | 4 | 120 |
| `unique_state20<=0.1` | +0.004 | +0.000 | 2/0/23 | 6/131 | 4 | 121 |
| `noop_hud40>=0.8` | +0.000 | +0.000 | 1/0/24 | 2/131 | 4 | 125 |

## Decision

No exact checkpoint gate beat unconditional retry while retaining a positive game-cluster lower bound. Stagnation gates mostly withheld resets from failed runs and sharply reduced the proxy gain, while all four late successes remained outside the useful gates. Cycle-only gates filtered some late successes but fell to near-zero or negative robust gain. Retain unconditional one-shot retry for the matched arm.
