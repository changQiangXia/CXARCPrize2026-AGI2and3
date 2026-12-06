# H25: Goal-Aware Component-Click Route Model

Recorded:

- UTC: `2026-10-25T06:20:00Z`
- UTC+8: `2026-10-25T14:20:00+08:00`

## Pre-registration

- Hypothesis H1: reranking non-border component-center clicks by the
  probability that the click reaches the next verified successful-route frame
  improves complete-engine RHAE and completed levels over random.
- Required evidence: positive net levels and RHAE on both parametric-25 and
  Skyfall, with no game losing two or more levels.
- MDE: `+0.5` mean RHAE.
- Kill rule: any panel has a negative net-level delta.
- Cost ceiling: 15 minutes of local inference.

## Offline result

The model was trained on 51 official-public eligible checkpoints, 456 component
centers, and 83 positive route-equivalence candidates from 12 games.

- game-grouped top-1 `0.2353` versus `0.1176` deterministic fallback;
- game W/T/L `6/4/2`;
- game-cluster lower bound `+0.0318`;
- fixed split `0.0938` versus `0.1563`.

The fixed split reversal prevented treating the offline result as confirmed.

## Complete-engine result

Parametric-25, 300 actions, three seeds:

| Metric | Result |
|---|---:|
| pairs | 75 |
| net level delta | `-5` |
| mean level delta | `-0.0667` |
| mean RHAE delta | `-0.2470` |
| score W/T/L | `9/52/14` |

The preregistered kill rule fired on parametric-25. No three-seed Skyfall run
was spent. A 120-action Skyfall smoke had only `+1` level in one game, which
does not offset the parametric regression.

## Decision

Reject. Keep the route-equivalence audit as evidence about goal-aware labels,
but do not embed the click model or policy.

Artifacts:

- `research/ARC3_CLICK_ROUTE_MODEL_AUDIT.json`
- `research/ARC3_ROUTE_CLICK_POLICY_SMOKE.json`
- `research/ARC3_ROUTE_CLICK_POLICY_AUDIT.json`
- `research/ARC3_ROUTE_CLICK_POLICY_SKYFALL_SMOKE.json`
