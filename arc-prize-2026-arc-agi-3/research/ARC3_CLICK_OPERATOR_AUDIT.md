# ARC3 Click-Operator Audit

- Created: `2026-10-24T19:30:50.187625+00:00`
- Dataset credit: Xin Mao and ARC-AGI Open Source Community (2026), CC-BY-4.0
- Dataset URL: https://www.kaggle.com/datasets/maoxin123/arc3-25-optimal-solutions
- State-evidence SHA-256: `33a45ac0c29fbd9ba972aedb23f5029ab6a8e19f43bdae90bb01319e34423084`
- Games/windows: `6` / `701`
- Expected/audited games: `6` / `6`
- Missing games: `[]`

| Strategy | State hits | Rate | Exact actions | Errors | Paired delta | Bootstrap lower | W/L/T |
|---|---:|---:|---:|---:|---:|---:|---:|
| legacy | 0/701 | 0.000 | 0 | 0 | +0.000 | +0.000 | 0/0/0 |
| safe_components | 227/701 | 0.324 | 85 | 0 | +0.221 | +0.078 | 6/0/0 |
| repeat_radius_16 | 235/701 | 0.335 | 91 | 0 | +0.229 | +0.080 | 6/0/0 |
| last_click_first | 235/701 | 0.335 | 91 | 0 | +0.229 | +0.080 | 6/0/0 |
| repeat_click_first | 235/701 | 0.335 | 91 | 0 | +0.229 | +0.080 | 6/0/0 |
| shape_nearest_guarded | 210/701 | 0.300 | 74 | 0 | +0.206 | +0.065 | 5/0/1 |
| shape_nearest_count8 | 280/701 | 0.399 | 114 | 0 | +0.275 | +0.091 | 5/0/1 |
| shape_nearest_count1 | 235/701 | 0.335 | 91 | 0 | +0.229 | +0.080 | 6/0/0 |
| unique_shape_guarded | 16/701 | 0.023 | 1 | 0 | +0.018 | +0.000 | 2/0/4 |
| unique_area_guarded | 5/701 | 0.007 | 0 | 0 | +0.010 | +0.000 | 1/0/5 |
| combined_unique_successors | 235/701 | 0.335 | 91 | 0 | +0.229 | +0.080 | 6/0/0 |

## Paired against current click-first fallback

| Strategy | Delta vs `repeat_radius_16` | Bootstrap lower | W/L/T |
|---|---:|---:|---:|
| safe_components | -0.008 | -0.017 | 0/3/3 |
| repeat_radius_16 | +0.000 | +0.000 | 0/0/6 |
| last_click_first | +0.000 | +0.000 | 0/0/6 |
| repeat_click_first | +0.000 | +0.000 | 0/0/6 |
| shape_nearest_guarded | -0.022 | -0.074 | 1/4/1 |
| shape_nearest_count8 | +0.046 | +0.009 | 3/2/1 |
| shape_nearest_count1 | +0.000 | +0.000 | 0/0/6 |
| unique_shape_guarded | -0.211 | -0.447 | 0/5/1 |
| unique_area_guarded | -0.219 | -0.476 | 0/5/1 |
| combined_unique_successors | +0.000 | +0.000 | 0/0/6 |

Successful public-route click ranking audit. It validates canonical-state selection but is not a hidden-score estimate.
