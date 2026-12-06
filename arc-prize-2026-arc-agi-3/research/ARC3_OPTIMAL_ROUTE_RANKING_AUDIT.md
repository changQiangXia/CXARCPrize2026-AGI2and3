# ARC3 Optimal-Route Ranking Audit

- Created: `2026-10-24T19:21:41.359568+00:00`
- Dataset license: `CC-BY-4.0`
- Dataset credit: Xin Mao and ARC-AGI Open Source Community (2026), CC-BY-4.0
- Dataset URL: https://www.kaggle.com/datasets/maoxin123/arc3-25-optimal-solutions
- Routes SHA-256: `fd389e5736377129874f604c01520fc8fb36c6b74bbe3dbf263ae457a0536bbe`
- State-evidence SHA-256: `33a45ac0c29fbd9ba972aedb23f5029ab6a8e19f43bdae90bb01319e34423084`
- Games/checkpoints: `24` / `623`
- Expected/audited games: `25` / `24`
- Missing games: `['m0r0']`
- Checkpoint offsets: `[4, 8, 16, 24, 32, 48, 64]`

| Strategy | Rank-1 action | Rank-1 state | Any state | Rank-1 state game-bootstrap lower | Probe errors |
|---|---:|---:|---:|---:|---:|
| conditional_noop | 0.396 | 0.398 | 0.491 | 0.282 | 0 |
| continuation | 0.396 | 0.398 | 0.491 | 0.282 | 0 |
| current | 0.242 | 0.246 | 0.417 | 0.179 | 0 |

## Paired ranking deltas vs current

| Strategy | Mean rank-1 state delta | Game-bootstrap lower | Win/loss/tie games |
|---|---:|---:|---:|
| conditional_noop | +0.123 | +0.088 | 13/0/11 |
| continuation | +0.123 | +0.088 | 13/0/11 |

## Strata

| Stratum | Strategy | Checkpoints | Rank-1 state | Any state |
|---|---|---:|---:|---:|
| cycle | conditional_noop | 0 | 0.000 | 0.000 |
| cycle | continuation | 0 | 0.000 | 0.000 |
| cycle | current | 0 | 0.000 | 0.000 |
| no_cycle | conditional_noop | 623 | 0.398 | 0.491 |
| no_cycle | continuation | 623 | 0.398 | 0.491 |
| no_cycle | current | 623 | 0.246 | 0.417 |
| offset_ge_48 | conditional_noop | 38 | 0.421 | 0.500 |
| offset_ge_48 | continuation | 38 | 0.421 | 0.500 |
| offset_ge_48 | current | 38 | 0.263 | 0.500 |
| offset_lt_48 | conditional_noop | 585 | 0.397 | 0.491 |
| offset_lt_48 | continuation | 585 | 0.397 | 0.491 |
| offset_lt_48 | current | 585 | 0.244 | 0.412 |

Independent successful-route ranking audit; not a hidden-score estimate and not sufficient for promotion without matched A/B.
