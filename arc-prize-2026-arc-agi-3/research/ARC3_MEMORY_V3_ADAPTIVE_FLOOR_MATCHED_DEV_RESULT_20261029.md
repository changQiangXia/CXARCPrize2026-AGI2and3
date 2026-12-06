# ARC3 memory-v3 vs adaptive-floor matched dev result

> Correction at `2026-10-29 05:28 Asia/Shanghai`: scoring submission
> `57746633` returned **`0.00`**. The positive matched-dev interpretation below
> is retained for failure analysis only. Adaptive-floor v1 is not the current
> champion and must not be the base of the next scoring candidate.

- Recorded at: 2026-10-29 02:45 Asia/Shanghai (UTC+8)
- UTC equivalent: 2026-10-28T18:45Z
- Control: `intoxicatinglips/arc3-memory-v3-startup-hardened` version 1
- Treatment: `intoxicatinglips/arc3-memory-v3-adaptive-floor` version 1
- Remote status: both completed successfully, as confirmed by the user
- Competition submission/scoring: not performed

## Technical result

Both arms ran one pass over the same ten games.

- Preflight was ready on the expected NVIDIA RTX PRO 6000.
- Solved-level memory installed and was enabled in both arms.
- Treatment installed both adaptive hooks: vision scale and dynamic drain.
- The adaptive controller emitted 587 records across ten agent telemetry
  streams.
- Context budget varied within `81,920-118,272` tokens.
- Image scale varied across all bounded levels `4, 6, 8, 10`.
- Drain varied within `40,140-57,953` tokens.
- No telemetry value violated the configured limits.
- The circuit breaker was installed but never triggered:
  `fallback_count=0`, `triggered=false`.
- No traceback, CUDA error, OOM, kernel death, or benchmark failure marker was
  found in either kernel log.
- Each arm produced ten prompt, event, request, and transcript artifacts.

The observed analyzer timeout counts were 10 for control and 8 for treatment;
both notebooks still completed all ten games and regenerated final diagnostics.

## Dev performance

| Metric | Control | Adaptive floor | Delta |
| --- | ---: | ---: | ---: |
| Mean game score | 67.49 | 77.80 | +10.31 |
| Median game score | 64.88 | 100.00 | +35.12 |
| Completed levels | 58 | 63 | +5 |
| Fully won games | 3 | 6 | +3 |
| Total actions | 2317 | 2234 | -83 |
| Total tokens | 1,543,773 | 1,417,793 | -125,980 |
| Job duration | 45m 10s | 45m 00s | -10s |

Per-game comparison:

| Game | Control score | Adaptive score | Delta | Control levels | Adaptive levels |
| --- | ---: | ---: | ---: | ---: | ---: |
| ar25-0c556536 | 58.33 | 100.00 | +41.67 | 6 | 8 |
| ft09-0d8bbf25 | 100.00 | 100.00 | 0.00 | 6 | 6 |
| lp85-305b61c3 | 100.00 | 100.00 | 0.00 | 8 | 8 |
| r11l-495a7899 | 71.43 | 42.26 | -29.17 | 5 | 4 |
| re86-8af5384d | 41.67 | 77.78 | +36.11 | 5 | 7 |
| sb26-7fbdac44 | 100.00 | 100.00 | 0.00 | 8 | 8 |
| sc25-635fd71a | 44.69 | 24.64 | -20.05 | 4 | 4 |
| tr87-cd924810 | 71.43 | 100.00 | +28.57 | 5 | 6 |
| tu93-0768757b | 55.42 | 33.33 | -22.08 | 7 | 5 |
| vc33-5430563c | 31.96 | 100.00 | +68.04 | 4 | 7 |

## Interpretation and caveats

This is positive evidence for resource adaptation:

- All three control wins remained wins.
- Three additional games became full wins: `ar25`, `tr87`, and `vc33`.
- Two partial games improved substantially: `re86` and the three full wins.
- Treatment used fewer actions and fewer tokens in aggregate.

The result is not a hidden-leaderboard estimate:

- This is one stochastic ten-game dev pass, not a repeated matched experiment.
- Three games regressed: `tu93`, `r11l`, and `sc25`.
- The treatment's telemetry shows aggressive movement to image scale 4 under
  context pressure, which may harm tasks requiring spatial fidelity.
- The exact contribution of context budget, image scaling, and drain cannot be
  separated from this one-factor package by this run alone.

## Current decision

Adaptive-floor v1 was promoted to scoring and returned `0.00`. It is now
online-rejected. The matched-dev gain is retained as a negative transfer
example and cannot be used to promote its descendants unchanged.

## Local receipts

- Control output:
  `artifacts/dev/arc3_memory_v3_startup_hardened_v1/`
- Treatment output:
  `artifacts/dev/arc3_memory_v3_adaptive_floor_v1/`
- Control benchmark SHA-256:
  `6800ff5ed7871d69320a160401aa08ce3facf2cffe1d688ae93cfd6286f8ce67`
- Treatment benchmark SHA-256:
  `cc7c697cf4b8ae4adc786633f8e40b24a71273c0666cbcebd66630ae78162db5`
