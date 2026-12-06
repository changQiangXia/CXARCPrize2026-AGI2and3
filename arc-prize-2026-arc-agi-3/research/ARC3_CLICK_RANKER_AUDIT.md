# ARC3 Generic Click Ranker

- Created: `2026-10-24T19:21:36.741537+00:00`
- Games/groups: `18` / `1364`
- Validation: leave-one-game-out

| Ranker | Top-1 | Groups | Rate | Game bootstrap lower |
|---|---:|---:|---:|---:|
| model_top1 | 210 | 1364 | 0.154 | 0.025 |
| largest | 70 | 1364 | 0.051 | 0.060 |
| nearest_previous | 452 | 1364 | 0.331 | 0.086 |
| production_fallback | 436 | 1364 | 0.320 | 0.193 |
| same_color_nearest | 421 | 1364 | 0.309 | 0.138 |
| same_color_shape_nearest | 464 | 1364 | 0.340 | 0.120 |
| same_shape_nearest | 410 | 1364 | 0.301 | 0.091 |

## Model vs production fallback

- Mean game-level delta: `-0.248`
- Bootstrap lower bound: `-0.391`
- Win/loss/tie games: `3/11/4`

Successful public-route component-ranking evidence. It is not a hidden-score estimate and still requires native-engine and game-disjoint confirmation.
