# ARC3 Official-Public Click Counterfactual Effects

Recorded:

- UTC: `2026-10-25T05:51:17Z`
- UTC+8: `2026-10-25T13:51:17+08:00`

## Dataset

Path:

`datasets/arc3_public_click_counterfactual_v1/`

The builder restored official-public checkpoints from the CC-BY-4.0 optimal
route dataset, selected component centers plus the actual route-next click,
and executed each candidate on an independent deep copy.

Counts:

| Item | Value |
|---|---:|
| Click-visible games | 18 |
| Checkpoints | 439 |
| Executed click records | 4,269 |
| Probe errors | 0 |
| Duplicate record IDs | 0 |
| Train/validation game overlap | 0 |

Effects:

| Class | Count |
|---|---:|
| `gameplay_change` | 1,163 |
| `hud_only` | 1,299 |
| `noop` | 1,791 |
| `level_completed` | 16 |

## ExtraTrees click scorer

Model:

`models/arc3_click_effect_extratrees_v1.json`

The scorer uses component geometry and object-relative click features without
game ID or hidden state. It contains 64 shallow trees and is 508,844 bytes.

Game-grouped results:

| Signal | Result |
|---|---:|
| Binary AUC | `0.6776` |
| Balanced accuracy | `0.6262` |
| Accuracy | `0.6793` |
| Model top-1 effective click rate | `34.85%` |
| Random top-1 effective rate | `27.05%` |
| Largest-component top-1 effective rate | `24.83%` |
| Oracle group with at least one effective click | `70.62%` |

The model improved top-1 effective click selection by `7.80` points over
random and `10.02` points over the largest-component heuristic. Pure-Python
tree inference exactly matches sklearn predictions.

## Complete-game policy rejection

A random-modality policy that used the click scorer to rerank only MOUSE
candidates was tested:

- parametric-25, three seeds, 300 actions:
  - net `-5` levels;
  - score wins/ties/losses `8/58/9`;
  - mean score delta `-0.0399`;
- Skyfall, three seeds:
  - net `0` levels;
  - score wins/ties/losses `6/25/2`;
  - mean score delta `+0.0074`.

Decision: reject as an autonomous policy. Keep the scorer only as a
goal-agnostic click-target prior inside `counterfactual_click_scores()`.

## Candidate coverage and route equivalence

The original click dataset deliberately adds the route-next coordinate as an
oracle record so that every route click has an effect label. That coordinate is
not a legal runtime candidate. After removing it:

- only `32/182 = 17.58%` of route clicks are exact non-border component
  centers;
- `92/182` route clicks are inside some non-border component;
- `67/182` are on interior background;
- `23/182` are border-related.

Component-center clicks that reach the exact next route frame cover
`51/182 = 28.02%` of route-click checkpoints. A Logistic model trained on this
goal-aware equivalence target reached grouped top-1 `0.2353` versus `0.1176`
for deterministic fallback, with game W/T/L `6/4/2` and a game-cluster lower
bound of `+0.0318`. The fixed split reversed (`0.0938` versus `0.1563`), and the
complete policy lost `5` net levels with mean RHAE `-0.2470` over parametric-25,
300 actions, and three seeds.

Native-engine tolerance explains why center-only candidate generation is too
narrow:

| Offset from route click | Same route-next state |
|---|---:|
| exact | `182/182` |
| one cell positive row | `161/181` |
| one cell positive column | `162/181` |
| one cell negative row | `139/180` |
| one cell negative column | `136/180` |

Four-cell movement falls to `82/708 = 11.58%`. The next useful direction is
therefore region-level candidate generation followed by goal-conditioned
selection, not another component-center-only ranker or dense exact-pixel
heatmap.

## Integration and latency

The compact model is written into the candidate notebook as
`/kaggle/arc3_click_effect_model.json`. The sandbox loads it once per tool call
and returns ranked component centers.

On the 475-action public benchmark payload, click scoring takes about `0.47s`.
The full prompt remains below its 2,500-character budget, and every model/tool
switch has a matched off state.

## Artifacts

- [Dataset manifest](/root/autodl-tmp/arc-prize-2026-arc-agi-3/datasets/arc3_public_click_counterfactual_v1/manifest.json)
- [Dataset README](/root/autodl-tmp/arc-prize-2026-arc-agi-3/datasets/arc3_public_click_counterfactual_v1/README.md)
- [Click model](/root/autodl-tmp/arc-prize-2026-arc-agi-3/models/arc3_click_effect_extratrees_v1.json)
- [Click model audit](/root/autodl-tmp/arc-prize-2026-arc-agi-3/research/ARC3_CLICK_EFFECT_MODEL_AUDIT.json)
- [Parametric policy audit](/root/autodl-tmp/arc-prize-2026-arc-agi-3/research/ARC3_CLICK_MODEL_POLICY_AUDIT.json)
- [Skyfall policy audit](/root/autodl-tmp/arc-prize-2026-arc-agi-3/research/ARC3_CLICK_MODEL_POLICY_SKYFALL_AUDIT.json)
- [Click tolerance audit](/root/autodl-tmp/arc-prize-2026-arc-agi-3/research/ARC3_CLICK_TOLERANCE_AUDIT.json)
- [Route-equivalence model audit](/root/autodl-tmp/arc-prize-2026-arc-agi-3/research/ARC3_CLICK_ROUTE_MODEL_AUDIT.json)
- [Route-click policy audit](/root/autodl-tmp/arc-prize-2026-arc-agi-3/research/ARC3_ROUTE_CLICK_POLICY_AUDIT.json)
