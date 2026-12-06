# ARC3 Click Tolerance and Candidate Generation

Recorded:

- UTC: `2026-10-25T06:20:00Z`
- UTC+8: `2026-10-25T14:20:00+08:00`

## Decision

The dominant click-candidate problem is candidate coverage, not another
pointwise ranker. A route-click target is:

- inside a non-border component: `92/182`;
- on interior background: `67/182`;
- on a border-touching component: `21/182`;
- on border background: `2/182`.

An exact non-border component-center candidate covers only `32/182 = 17.58%`.
Expanding to Manhattan distance `<=2` from a component center covers
`95/182 = 52.20%`. Component-center-only models therefore cannot solve most
route clicks, especially `lf52` and `bp35` background/target clicks.

## Native click tolerance

The exact public engines were restored at 182 route-click checkpoints. The
verified click was moved by small cardinals and the resulting visible state was
compared exactly with the original route-next frame.

| Offset `(row, col)` | State matches | Rate |
|---|---:|---:|
| exact | `182/182` | `100.00%` |
| `(1,0)` | `161/181` | `88.95%` |
| `(0,1)` | `162/181` | `89.50%` |
| `(-1,0)` | `139/180` | `77.22%` |
| `(0,-1)` | `136/180` | `75.56%` |
| `(2,0)` | `134/178` | `75.28%` |
| `(0,2)` | `143/176` | `81.25%` |
| `(-2,0)` | `101/180` | `56.11%` |
| `(0,-2)` | `76/179` | `42.46%` |
| distance 4 | `82/708` | `11.58%` |

All probes completed with zero probe errors. The direction is asymmetric and
game-specific, so a fixed offset is not a general rule. The result does support
region-level interactive targets rather than exact-pixel-only candidates.

## Failed rankers

### Expanded point pool ranked by immediate effect

A deterministic pool of all component centers, 256 interior 4px anchors, and
64 border anchors averaged `311.84` points per state. Its unranked recall was
high:

| Pool | exact | within 1 | within 2 |
|---|---:|---:|---:|
| non-border component centers | `17.58%` | `34.62%` | `52.20%` |
| all component centers | `21.98%` | `39.56%` | `57.69%` |
| expanded region anchors | `26.92%` | `53.30%` | `91.21%` |

The existing click-effect prior then destroyed this coverage:

- component-center top5 within 2: `34.62%`;
- expanded model top5 within 2: `19.23%`;
- expanded family-quota top5 within 2: `20.88%`.

Immediate gameplay effect is not a click-placement objective. The bottleneck is
choosing a semantic region under the current goal, not learning another
pointwise effect score.

### Full-board exact heatmap

A 3.4M-parameter dilated CNN predicted a 64x64 target over 182 states.
Game-grouped exact top-1 was `0.0000`; within Manhattan distance 2 was
`1.65%`, versus `29.12%` for repeat-last-click. Reject.

### Coarse 16x16 heatmap

Downsampling the board and target to 16x16 still produced exact top-1 `0.0000`
and within-distance-2 `0.55%`. The failure was not merely the 4096-way
classification cardinality. Reject.

### Goal-aware component-center route model

Component centers that reached the exact next route frame were used as
goal-aware labels:

- 51 eligible checkpoints, 456 candidates, 83 positive-equivalence centers;
- 12 games;
- Logistic grouped top-1 `0.2353` versus `0.1176` deterministic fallback;
- game W/T/L `6/4/2`, paired game-cluster lower bound `+0.0318`;
- fixed validation reversed to `0.0938` versus `0.1563`.

The complete-engine policy was negative:

- parametric-25, 300 actions, three seeds:
  net `-5` levels, mean RHAE delta `-0.2470`, W/T/L `9/52/14`;
- Skyfall 120-action smoke was only `+1` level and one positive pair;
- reject as a policy.

## Transferable lessons

1. Optimize candidate recall before reranking.
2. Include object interiors, interior background action regions, and
   border/HUD regions; component centers alone are incomplete.
3. Verify click tolerance per game/mechanism before using coarse sampling.
4. A pointwise goal-aware component ranker can improve same-state target
   ranking yet still lose complete-game RHAE.
5. The next useful click experiment should generate a small set of regions,
   let goal reasoning select a region, then deterministically choose a legal
   point inside it. Dense pixel regression is not justified by current data.

Artifacts:

- `research/ARC3_CLICK_TOLERANCE_AUDIT.json`
- `research/ARC3_CLICK_ROUTE_MODEL_AUDIT.json`
- `models/arc3_click_route_equivalence_v1.json`
- `research/ARC3_ROUTE_CLICK_POLICY_AUDIT.json`
- `research/ARC3_ROUTE_CLICK_POLICY_SKYFALL_SMOKE.json`

Reproduction:

```bash
external/arc-agi-parametric-25/.venv/bin/python \
  -m src.audit_arc3_click_tolerance \
  --output research/ARC3_CLICK_TOLERANCE_AUDIT.json
```
