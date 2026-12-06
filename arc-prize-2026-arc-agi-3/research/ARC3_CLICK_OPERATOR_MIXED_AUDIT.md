# ARC3 Click-Operator Audit

- Created: `2026-10-24T19:30:49.605636+00:00`
- Dataset credit: Xin Mao and ARC-AGI Open Source Community (2026), CC-BY-4.0
- Dataset URL: https://www.kaggle.com/datasets/maoxin123/arc3-25-optimal-solutions
- State-evidence SHA-256: `33a45ac0c29fbd9ba972aedb23f5029ab6a8e19f43bdae90bb01319e34423084`
- Games/windows: `12` / `1298`
- Expected/audited games: `13` / `12`
- Missing games: `['bp35']`

| Strategy | State hits | Rate | Exact actions | Errors | Paired delta | Bootstrap lower | W/L/T |
|---|---:|---:|---:|---:|---:|---:|---:|
| legacy | 26/1298 | 0.020 | 8 | 0 | +0.000 | +0.000 | 0/0/0 |
| safe_components | 227/1298 | 0.175 | 85 | 0 | +0.089 | -0.016 | 6/3/3 |
| repeat_radius_16 | 237/1298 | 0.183 | 93 | 0 | +0.093 | -0.013 | 6/3/3 |
| last_click_first | 317/1298 | 0.244 | 154 | 0 | +0.150 | +0.071 | 8/1/3 |
| repeat_click_first | 306/1298 | 0.236 | 148 | 0 | +0.139 | +0.064 | 8/1/3 |
| shape_nearest_guarded | 295/1298 | 0.227 | 141 | 0 | +0.140 | +0.071 | 9/1/2 |
| shape_nearest_count8 | 368/1298 | 0.284 | 183 | 0 | +0.180 | +0.079 | 9/1/2 |
| shape_nearest_count1 | 315/1298 | 0.243 | 154 | 0 | +0.149 | +0.069 | 8/1/3 |
| unique_shape_guarded | 33/1298 | 0.025 | 11 | 0 | +0.007 | -0.021 | 3/2/7 |
| unique_area_guarded | 19/1298 | 0.015 | 7 | 0 | -0.000 | -0.023 | 2/2/8 |
| combined_unique_successors | 316/1298 | 0.243 | 154 | 0 | +0.150 | +0.069 | 8/1/3 |

## Paired against current click-first fallback

| Strategy | Delta vs `repeat_radius_16` | Bootstrap lower | W/L/T |
|---|---:|---:|---:|
| safe_components | -0.004 | -0.013 | 0/4/8 |
| repeat_radius_16 | +0.000 | +0.000 | 0/0/12 |
| last_click_first | +0.056 | +0.000 | 2/0/10 |
| repeat_click_first | +0.045 | +0.000 | 2/0/10 |
| shape_nearest_guarded | +0.047 | -0.038 | 5/4/3 |
| shape_nearest_count8 | +0.087 | +0.037 | 7/2/3 |
| shape_nearest_count1 | +0.056 | +0.000 | 2/0/10 |
| unique_shape_guarded | -0.086 | -0.323 | 1/6/5 |
| unique_area_guarded | -0.094 | -0.343 | 1/6/5 |
| combined_unique_successors | +0.057 | +0.000 | 2/0/10 |

Successful public-route click ranking audit. It validates canonical-state selection but is not a hidden-score estimate.
