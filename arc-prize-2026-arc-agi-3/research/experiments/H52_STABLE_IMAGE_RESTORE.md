# H52: Pressure-Validated Image Restore

Registered at `2026-10-29 03:10 Asia/Shanghai` after the adaptive-floor v1
matched dev run.

## Observation

Adaptive-floor v1 telemetry contains 22 image-scale restores triggered by level
progress. Of those:

- 18 were reversed to a lower scale within five turns;
- 21 were reversed within ten turns.

In the three score regressions:

- `tu93`: one restore, reversed within five turns;
- `r11l`: two restores, both reversed within five turns;
- `sc25`: four restores, all reversed within five turns.

The restore is not validated against the next prompt's context pressure. A new
level therefore receives a larger image before the controller knows whether
the prompt fits.

## Hypothesis

Keeping image scale unchanged at a level boundary and allowing the normal
`observe_prompt` path to restore it later will remove most image-scale churn
without reducing completed levels. Context budget growth at level progress is
unchanged.

## Candidate

- Directory: `kaggle_kernels/arc3_adaptive_floor_stable_restore/`
- Kernel: `intoxicatinglips/arc3-memory-v3-adaptive-floor-stable-restore`
- Notebook SHA-256:
  `cd7bd2dbfe60b9940350617e949796892d9afa3aa4fd303e219b45a9bff295d6`
- Control: adaptive-floor v1
- Control notebook SHA-256:
  `696f82dd71b34a79c4a77317e20ca06f39e13976e7b4e028008bcdc950910c26`
- Image floor remains 4.
- Context budget and drain behavior remain unchanged.
- Validator:
  `src/validate_arc3_adaptive_floor_stable_restore_candidate.py`

## Pre-Registered Evaluation

- Panel: the same ten-game dev panel as adaptive-floor v1;
- one matched pass for direction;
- primary metric: paired mean official score;
- MDE: `+1.0` points;
- hard gates:
  - total completed levels do not decrease;
  - no existing full win becomes a non-win;
  - breaker remains untriggered;
  - no fatal startup/timeout/OOM regression;
  - improvement is not driven by one game.

## Kill Rule

Reject if any existing full win is lost, completed levels fall, the mean score
falls, or the stability guard fails to reduce restore/downgrade churn in
telemetry.

## Status

Static and fixed-trace validation passed. No kernel push, remote dev, or
competition score exists for this candidate. The fixed request traces only
showed four restore events, so the main evidence is the active v1 telemetry,
not counterfactual replay.
