# ARC3 history-cycle audit

Recorded at `2026-10-29 11:17 Asia/Shanghai`.

## Scope

All 500 Tufa benchmark histories were replayed through the exact public
environments. At every executed action, the audit records:

- exact whole-frame hash before the action;
- normalized action signature;
- exact no-op status after the action;
- whether the pre-action state was seen before in the same level;
- whether the exact `(level, state, action)` pair was seen before;
- whether the action returned to a previously seen state.

Machine artifact:

`research/ARC3_HISTORY_CYCLE_AUDIT_20261029.json`

Command:

```bash
PYTHONPATH=$PWD \
  external/arc-agi-parametric-25/.venv/bin/python \
  -m src.audit_arc3_history_cycles
```

## Results

- 500 runs replayed;
- 0 replay errors;
- 68,682 executed actions;
- exact no-op: 7,855 (`11.44%`);
- repeated no-op state-action: 2,272 (`3.31%`);
- guard-scoped actionable repeated no-op (level >=2, non-RESET):
  **387 (`0.56%`)**;
- repeated state-action: 6,650 (`9.68%`);
- repeated pre-action state: 11,124 (`16.19%`);
- return to a previously seen state: 3,391 (`4.94%`).

Level-1 exact repeated no-op exposure, added during the 2026-10-30 H82 audit:

- non-RESET level-1 repeated no-op state-action: **1,885 (`2.74%`)**;
- runs with at least one such pair: **107/500**;
- positive cohort: `150/30,737 = 0.49%`, `13/252` runs;
- zero-score cohort: `1,735/37,945 = 4.57%`, `94/248` runs;
- zero-score action-rate ratio versus positive: `9.37x`.

This supports H82's overridable level-1 cycle breaker as a targeted zero-score
intervention. It does not prove that replacing the repeated action would solve
the level.

| Cohort | Runs | Actions | Exact no-op | Repeated no-op state-action | Repeated state-action | Median run repeat rate |
|---|---:|---:|---:|---:|---:|---:|
| Positive score | 252 | 30,737 | **6.06%** | **1.75%** | **7.05%** | **1.04%** |
| Zero score | 248 | 37,945 | **15.79%** | **4.57%** | **11.81%** | **3.58%** |

The zero-score cohort has about 2.6x the exact-no-op rate and 1.7x the repeated
state-action rate of the positive cohort.

## Interpretation

The guardable set is the intersection of exact no-op and a previously observed
identical state-action pair. It is `3.31%` overall and `4.57%` in the
zero-score cohort. This is a moderate but concrete exposure.

However, H80 inherits `ARC3_GUARDS_FROM_LEVEL=2` and does not guard RESET.
Under the exact production scope:

- only 387 actions are guardable (`0.56%`);
- all 387 are in positive-score runs (`1.26%` of their actions);
- zero-score runs have zero guardable actions.

The apparent zero-score no-op burden is not addressable by H80's level-2
guard. H82 therefore tests a materially different level-1 guard with strict
whole-frame identity and an immediate-reissue override.

The result does not prove that every repeated action is avoidable. Identical
whole frames can still hide off-screen counters or timers. This is why H80
uses the strict whole-frame identity and always permits an immediate
re-issue.

## Claim boundary

The counts come from a fixed public Qwen3.6 reference policy. They are not
estimates of Flash-Next blocked counts and not causal score evidence.
Correlation with zero score may partly reflect that stuck games have more
opportunities to repeat actions.
