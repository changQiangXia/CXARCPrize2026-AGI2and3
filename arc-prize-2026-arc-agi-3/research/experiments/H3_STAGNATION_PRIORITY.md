# Experiment Card: H3_STAGNATION_PRIORITY

- Date: 2026-10-22 UTC
- H0: Stagnation priority decay does not improve the 15-game panel.
- H1: Reallocating scheduler slots from stagnant games improves aggregate
  completed levels and RHAE.
- Primary metric: mean RHAE over the fixed 15-game panel.
- MDE: `+2.0` RHAE versus v7.
- Change: multiply the existing D-prime priority by `0.65` after the soft
  stagnation threshold and by `0.40` after the hard threshold.
- Threshold: 120/180 actions or 80k/160k generated tokens since level
  progress, starting at level 2.
- Control: v7, same 15-game panel, concurrency 10, 10 minutes per game, no
  stagnation changes.
- Budget: 1.0 remote GPU-hour.
- Kill: panel mean falls, total completed levels fall, or fewer than two
  additional levels are completed.

## Mechanism

The single-game experiments showed that prompt/action interventions were noisy.
They also showed that stalled games can consume more than 150k generated tokens.
When more than 10 games compete for 10 slots, reducing a stagnant game's
priority lets a waiting game use the next context-trim handover.

## Results

- v7 completed the fixed 15-game integration baseline.
- v7 did not reach context trim, and its outer concurrency equalled the
  internal 10-slot gate. It therefore did not exercise the H3 handover path and
  is not a valid scheduler control for this hypothesis.
- H3 remains untested. The next version must let all 15 games reach the internal
  gate and must use a clean, duplicate-free guard configuration.

## Decision

- Do not attribute v7's first-wave/second-wave score difference to H3.
- Reuse v7 logs for local scheduler simulation.
- Any corrected scheduler dev run requires explicit user approval.
