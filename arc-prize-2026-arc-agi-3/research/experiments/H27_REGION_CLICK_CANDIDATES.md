# H27: Region-Level Click Candidate Generation

Recorded:

- UTC: `2026-10-25T06:23:09Z`
- UTC+8: `2026-10-25T14:23:09+08:00`

## Pre-registration

- Hypothesis H1: a deterministic runtime candidate set containing visible
  component centers, border component centers, a 4px interior layout grid, and
  border anchors, ranked by the existing click-effect prior, improves
  route-click recall@5 at Manhattan tolerance 2 by at least 20 percentage
  points over component-center-only candidates.
- Primary metric: route-click recall@5 with `distance <= 2`.
- MDE: `+0.20`.
- Required evidence: at least 9 of 15 represented games improve, and the
  expanded set also improves exact and distance-1 recall without using any
  route-future coordinate.
- Latency gate: one candidate-generation call must remain below 10 seconds on
  the longest available payload, with a hard sandbox limit of 30 seconds.
- Kill rule: under MDE, no majority-game improvement, privacy/leakage issue, or
  latency above budget.
- Cost ceiling: 15 minutes of local CPU.

## Candidate construction

The candidate list is generated only from the current visible board and recent
actions:

- non-border component centers;
- border-touching component centers;
- an interior anchor grid at 4px intervals;
- border row/column anchors at 4px intervals;
- optional previous-click neighborhood.

The route-next click is used only to score recall. Candidate order cannot use
`route_next_click`, `is_route_next_action`, future frames, game ID, or source ID.

## Status

Completed. Killed. No candidate integration, remote dev, push, submission,
polling, or training was performed.

## Result

The expanded pool averaged `311.84` candidates per state, including `22.91`
non-border component centers, `5.97` border component centers, `256` interior
4px grid anchors, and `64` border anchors.

With the existing click-effect ExtraTrees prior:

| Candidate ranker | top5 exact | top5 within 1 | top5 within 2 |
|---|---:|---:|---:|
| non-border component centers | `12.64%` | `20.33%` | `29.67%` |
| all component centers | `16.48%` | `24.73%` | `34.62%` |
| expanded model top5 | `8.79%` | `10.44%` | `19.23%` |
| expanded family quota top5 | `9.34%` | `13.19%` | `20.88%` |

Unranked pool recall exposes the real gap:

| Candidate pool | exact | within 1 | within 2 |
|---|---:|---:|---:|
| non-border centers | `17.58%` | `34.62%` | `52.20%` |
| all centers | `21.98%` | `39.56%` | `57.69%` |
| expanded region anchors | `26.92%` | `53.30%` | `91.21%` |

The family-quota treatment lost `13.74` points against all-component-center
ranking, with game W/T/L `2/3/10`. The model is trained for immediate effect,
not goal-relative click placement, and it systematically ranks low-value grid
anchors above route-relevant components.

Latency on the audit process was acceptable (`0.089s/state`, excluding sandbox
serialization), but recall failed the preregistered `+0.20` MDE.

Decision: reject model-ranked expanded point sets. Do not add hundreds of click
anchors to the runtime tool. A future click candidate generator should expose a
small number of semantic regions so the goal reasoning chooses the region,
rather than ask an immediate-effect model to pick exact points.
