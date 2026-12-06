# ARC-AGI-3 Level-1 Reset/Retry Audit

Created: `2026-10-25T09:32:09.230458+00:00`

Independent-pass proxy from the Tufa 25x20 corpus. A reset on the same model/context is not an independent attempt, so this is not a hidden-score estimate.

| First-attempt budget | Single coverage | Two attempts | Gain | Score proxy | W/L/T | Coverage lower | Score lower | Late-success risk |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 50 | 9.10 | 11.69 | +2.59 | 34.722 (-0.721) | 9/11/5 | +0.07 | -2.043 | 70 |
| 75 | 10.65 | 13.49 | +2.84 | 35.529 (+0.086) | 12/8/5 | +0.08 | -0.633 | 39 |
| 100 | 11.60 | 14.64 | +3.04 | 35.886 (+0.444) | 16/4/5 | +0.09 | +0.176 | 20 |
| 110 | 11.75 | 14.77 | +3.02 | 35.847 (+0.404) | 16/4/5 | +0.09 | +0.167 | 17 |
| 120 | 12.10 | 15.08 | +2.98 | 35.876 (+0.433) | 19/1/5 | +0.09 | +0.242 | 10 |
| 130 | 12.25 | 15.15 | +2.90 | 35.832 (+0.389) | 19/1/5 | +0.08 | +0.224 | 7 |
| 140 | 12.40 | 15.35 | +2.96 | 35.834 (+0.392) | 20/0/5 | +0.08 | +0.235 | 4 |
| 150 | 12.40 | 15.35 | +2.96 | 35.792 (+0.349) | 20/0/5 | +0.08 | +0.209 | 4 |
| 160 | 12.45 | 15.39 | +2.94 | 35.762 (+0.320) | 19/1/5 | +0.08 | +0.194 | 3 |
| 170 | 12.50 | 15.47 | +2.97 | 35.738 (+0.296) | 20/0/5 | +0.09 | +0.184 | 2 |
| 180 | 12.50 | 15.47 | +2.97 | 35.711 (+0.269) | 20/0/5 | +0.09 | +0.168 | 2 |
| 190 | 12.55 | 15.51 | +2.96 | 35.694 (+0.252) | 20/0/5 | +0.09 | +0.156 | 1 |
| 200 | 12.55 | 15.51 | +2.96 | 35.674 (+0.232) | 20/0/5 | +0.09 | +0.143 | 1 |

## Reachability-corrected proxy

The table above is retained for backward comparability, but it assumes every failed run could reach the retry threshold. The following table only permits RESET when the first run actually crosses that threshold. It still uses independent passes as the second-attempt distribution and therefore remains an offline proxy, not a hidden-score estimate.

| Retry budget | Reachable score proxy | Delta | W/L/T | Coverage gain | Score lower | Reachable resets | Late-success risk |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 50 | 34.720 | -0.723 | 9/11/5 | +2.583 | -2.045 | 315 | 70 |
| 75 | 35.376 | -0.066 | 10/9/6 | +2.415 | -0.722 | 255 | 39 |
| 100 | 35.693 | +0.250 | 13/5/7 | +2.195 | +0.051 | 207 | 20 |
| 110 | 35.655 | +0.212 | 12/5/8 | +2.093 | +0.029 | 192 | 17 |
| 120 | 35.669 | +0.227 | 14/3/8 | +1.850 | +0.090 | 170 | 10 |
| 130 | 35.620 | +0.178 | 14/2/9 | +1.550 | +0.060 | 152 | 7 |
| 140 | 35.599 | +0.157 | 14/1/10 | +1.370 | +0.073 | 131 | 4 |
| 150 | 35.562 | +0.120 | 14/1/10 | +1.203 | +0.052 | 116 | 4 |
| 160 | 35.543 | +0.101 | 14/1/10 | +1.067 | +0.039 | 99 | 3 |
| 170 | 35.523 | +0.080 | 14/0/11 | +0.905 | +0.036 | 85 | 2 |
| 180 | 35.505 | +0.063 | 14/0/11 | +0.833 | +0.028 | 75 | 2 |
| 190 | 35.489 | +0.046 | 12/0/13 | +0.557 | +0.017 | 61 | 1 |
| 200 | 35.478 | +0.035 | 10/0/15 | +0.505 | +0.011 | 50 | 1 |

## Leave-one-game-out threshold selection

Legacy full-attempt proxy:

- Selected thresholds: `{'120': 1, '140': 24}`
- Held-out mean score delta: `+0.383`
- Held-out W/L/T: `19/1/5`

Reachability-corrected proxy:

- Selected thresholds: `{'170': 24, '140': 1}`
- Held-out mean score delta: `+0.076`
- Held-out W/L/T: `13/1/11`

## Decision

Retain 140 actions as the current P0 threshold, but do not call it a zero-regression choice. Under the reachability-corrected proxy it keeps a positive game-cluster lower bound at a much lower estimated gain than the legacy table. A 170-action threshold is the lower-risk alternative because it has no game-level score regressions and fewer late-success exposures, at the cost of roughly half the reachable score proxy. Only a matched dev run can choose between 140 and 170. The reset must remain one-shot and separately switchable.

Conditional-gate follow-up: `research/ARC3_EXACT_CONDITIONAL_RETRY_AUDIT_20261025.md`.
