# ARC3 Production Action-Twin Gate

Recorded: `2026-10-31T05:50:39.514277+00:00`

## Data

- Event files: `231`
- Raw keyboard states: `14009`
- Unique state signatures: `10452`

## Game-disjoint OOF

| Metric | Value |
|---|---:|
| Model top-1 | 0.4721 |
| Repeat-last | 0.6393 |
| Mean game delta | -0.1190 |
| Game W/T/L | 1/0/13 |
| Cluster bootstrap 95% | [-0.3187, -0.0334] |

## Decision

- Status: `kill`
- Reason: At least one repeat-last, game-cluster, seven-game, or MDE gate failed.

Observational action imitation on public production logs. It is not a causal policy surrogate, hidden-score estimate, or authorization to train a LoRA, integrate a candidate, push, run dev, or submit.

