# Experiment Card: H2C_CONFIRM

- Date: 2026-10-22 UTC
- H0: The corrected re-grounding counter does not reproduce the v5 level gain.
- H1: The corrected counter fires at the 120-action soft threshold and
  preserves or improves the v5 result.
- Primary metric: RHAE on `wa30`.
- MDE: `+1.0` versus the v4 control.
- Change: count actions executed earlier within the same Python snippet, then
  run the same 20-minute `wa30` development configuration as v5.
- Control: v4 RHAE `2.22`, 1/9 levels.
- Budget: 1.0 remote GPU-hour.
- Kill: fewer than 2 completed levels, RHAE below `3.22`, or repeated
  re-grounding without a new plan.

## Expected observable

At least one `stagnation_reground` refusal should occur near 120 actions since
the last level transition. The second report, if reached, should occur after
the 60-action cooldown.

## Results

- Server ready after 979 seconds.
- Re-grounding fired at the soft threshold: 50 actions and 80,499 generated
  tokens without a level increase.
- The refusal spent zero environment actions.
- `wa30` nevertheless remained at 1/9 levels with RHAE `2.22`.
- `ft09` won all 6 levels in the same job, producing a two-game mean RHAE of
  `51.11`. This is a different game and cannot be attributed to the `wa30`
  intervention.

## Decision

- Kill confirmation: the corrected counter fired as designed, but the primary
  `wa30` score did not improve.
- Keep re-grounding available only as an opt-in experiment.
- Set both `ARC3_STAGNATION_BATCH_LIMIT=0` and
  `ARC3_STAGNATION_REGROUND=0` in the local candidate default.
