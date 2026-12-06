# ARC3 Memory Attribution Stage-0 Analysis

Created: `2026-10-25T11:59:15.135362+00:00`

Completed one-pass Stage-0 observations only. The observed-ten and stable-intersection comparisons are post hoc, cannot repair the preregistration mismatch, and do not establish a hidden-score difference.

## Formal gate

- Preregistered panel: `stable_screen`
- Missing games: `cd82, dc22, ls20`
- Extra games: `ar25, r11l, sc25, vc33`
- Stage-0 passed: `False`
- Advance to four passes: `False`

## Posthoc observed ten

| Metric | Value |
|---|---:|
| Control mean RHAE | 48.238 |
| Memory-on mean RHAE | 44.716 |
| Delta RHAE | -3.522 |
| Delta levels | +0.200 |
| Games W/L/T | 2/4/4 |
| Probability delta > 0 | 0.3042 |

## Posthoc stable intersection

Common games: `lp85, sb26, tr87, ft09, tu93, re86`

Delta RHAE: `-1.449`, CI95 `[-22.004, +15.155]`, games W/L/T `2/2/2`.

## Decision

The formal Stage-0 gate does not pass because the actual ten-game run does not match `stable_screen`. Memory telemetry, record validity, level-1 coverage, and the no-two-level-loss checks pass.

The one-pass posthoc score direction is negative, but it is inconclusive. Do not extend to four passes as though the preregistered gate passed, and do not claim that memory-off should replace memory-on.
