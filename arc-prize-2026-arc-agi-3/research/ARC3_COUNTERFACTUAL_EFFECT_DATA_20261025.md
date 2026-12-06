# ARC3 Official-Public Counterfactual Effect Data

Recorded:

- UTC: `2026-10-25T05:38:11Z`
- UTC+8: `2026-10-25T13:38:11+08:00`

This document records the first exact one-step counterfactual data build from
official public ARC-AGI-3 environments. It does not use parametric-25 or
Skyfall as training data and does not use hidden data.

## Dataset

Path:

`datasets/arc3_public_counterfactual_v1/`

Source:

- official competition public environment files;
- `maoxin123/arc3-25-optimal-solutions` under CC-BY-4.0, used only to restore
  reproducible route prefixes.

The environment API was restored at each selected successful-route checkpoint.
Every available control among `UP/DOWN/LEFT/RIGHT/INTERACT` was executed on an
independent deep copy. No unselected action was assumed negative.

Counts:

| Item | Value |
|---|---:|
| Games represented | 25 |
| Games with control-visible records | 19 |
| Checkpoints | 646 |
| Executed action records | 2,259 |
| Probe errors | 0 |
| Duplicate record IDs | 0 |
| Invalid split records | 0 |
| Train/validation game overlap | 0 |

Effect labels:

| Class | Count |
|---|---:|
| `gameplay_change` | 1,767 |
| `hud_only` | 242 |
| `noop` | 241 |
| `level_completed` | 9 |

Each record contains the observable board, action, recent actions, compact
features, effect class, changed bbox, before/after state hashes, route-next
action indicator, and fixed game-disjoint split. Competition-derived records
and environment files must remain private.

## Effect model

Model artifact:

`models/arc3_counterfactual_effect_logistic_v1.json`

The model predicts whether a legal control changes gameplay immediately. It is
a 14-feature standardized L2 Logistic model with class-balanced weights and no
game ID, source ID, hidden state, or checkpoint coordinate.

Game-grouped 5-fold results:

| Model | Accuracy | Balanced accuracy | AUC |
|---|---:|---:|---:|
| Action-only baseline | `0.4816` | `0.5256` | `0.4892` |
| ExtraTrees | `0.6879` | `0.5656` | `0.6388` |
| Logistic | `0.6901` | `0.6680` | `0.7488` |

Fixed 17/8 game split:

| Model | Balanced accuracy | AUC |
|---|---:|---:|
| Action-only baseline | `0.5169` | `0.4928` |
| Logistic | `0.6708` | `0.8063` |

Logistic beat the action-only AUC baseline in all five grouped folds. Its
balanced accuracy beat the baseline in four of five. This justifies integrating
it as an advisory immediate-effect safety prior, but not as an autonomous
policy.

The exported pure-NumPy inference has maximum parity error
`1.11e-16` against sklearn, and the sandbox-embedded coefficient copy is tested
against the exported artifact.

## Complete-game policy rejection

Two standalone policies were tested on evaluation-only panels:

1. always choose the highest predicted effective control;
2. random exploration with a model veto when the chosen control is below `0.5`
   and another control exceeds it by at least `0.05`.

Parametric-25, three seeds, 300 actions:

| Policy | Net levels vs random | Score W/T/L | Mean score delta |
|---|---:|---:|---:|
| highest probability | `-6` | `10/50/15` | `-0.1717` |
| random + model veto | `-4` | `7/57/11` | `-0.1043` |

Skyfall, three seeds, 300 actions:

| Policy | Net levels vs random | Score W/T/L | Mean score delta |
|---|---:|---:|---:|
| highest probability | `-1` | `5/25/3` | `+0.0013` |
| random + model veto | `+3` | `5/24/4` | `+0.0694` |

Decision: reject both as autonomous fallbacks. The model predicts immediate
gameplay change reasonably well, but that target does not encode goal progress,
planning, or reversibility. The mixed Skyfall result does not outweigh the
parametric regression.

## Production use

The candidate now exposes:

```text
counterfactual_effect_scores(limit=5)
```

inside the Python sandbox. The scored model can use these probabilities to
compare 2-5 proposed legal controls, while the prompt explicitly states that the
model is goal-agnostic and cannot select a policy alone.

The model is isolated by `ARC3_EPISTEMIC_EFFECT_MODEL`. Its matched arm is
`effect_model` in the local five-arm factorial.

## Artifacts

- [Dataset manifest](/root/autodl-tmp/arc-prize-2026-arc-agi-3/datasets/arc3_public_counterfactual_v1/manifest.json)
- [Dataset README](/root/autodl-tmp/arc-prize-2026-arc-agi-3/datasets/arc3_public_counterfactual_v1/README.md)
- [Effect model](/root/autodl-tmp/arc-prize-2026-arc-agi-3/models/arc3_counterfactual_effect_logistic_v1.json)
- [Effect model audit](/root/autodl-tmp/arc-prize-2026-arc-agi-3/research/ARC3_COUNTERFACTUAL_EFFECT_MODEL_AUDIT.json)
- [Highest-probability parametric audit](/root/autodl-tmp/arc-prize-2026-arc-agi-3/research/ARC3_COUNTERFACTUAL_POLICY_AUDIT.json)
- [Highest-probability Skyfall audit](/root/autodl-tmp/arc-prize-2026-arc-agi-3/research/ARC3_COUNTERFACTUAL_POLICY_SKYFALL_AUDIT.json)
- [Guarded parametric audit](/root/autodl-tmp/arc-prize-2026-arc-agi-3/research/ARC3_COUNTERFACTUAL_GUARDED_POLICY_AUDIT.json)
- [Guarded Skyfall audit](/root/autodl-tmp/arc-prize-2026-arc-agi-3/research/ARC3_COUNTERFACTUAL_GUARDED_POLICY_SKYFALL_AUDIT.json)
