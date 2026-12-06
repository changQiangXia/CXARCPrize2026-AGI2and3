# ARC-AGI-3 Mixed Route Modality Audit

Created: `2026-10-24T20:17:50.567685+00:00`

Verified successful-route checkpoints only. This measures local candidate coverage and canonical-state reachability, not hidden score.

## Overall

| Metric | V1 | V2 | Delta |
|---|---:|---:|---:|
| Click probes exposed | 100 | 398 | +298 |
| Any-probe canonical hits | 306 | 362 | +56 |

- Checkpoints: `623`
- Games: `24`
- V2 any-state rate: `0.581`
- V2 delta vs V1: `+0.090`
- Game-bootstrap 95% lower bound: `+0.025`
- Games with an incremental hit: `8`
- Counterfactual click errors: `0`

## By offset

| Offset | Checkpoints | V1 any | V2 any | V2 click exposed | V2 click hits |
|---:|---:|---:|---:|---:|---:|
| 4 | 172 | 0.384 | 0.465 | 114 | 14 |
| 8 | 153 | 0.464 | 0.549 | 98 | 13 |
| 16 | 112 | 0.562 | 0.661 | 67 | 11 |
| 24 | 83 | 0.566 | 0.675 | 51 | 9 |
| 32 | 65 | 0.615 | 0.708 | 43 | 6 |
| 48 | 24 | 0.458 | 0.583 | 15 | 3 |
| 64 | 14 | 0.571 | 0.571 | 10 | 0 |
