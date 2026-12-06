# ARC3 Route Recovery: Rich Pre-Action Features

Recorded: `2026-10-31T05:42:17.271400+00:00`

## Data boundary

Current and prior frames, prior actions/effects, candidate action, score and level only.

- Groups: `67`
- Candidates: `307`

## Game-disjoint OOF

| Metric | Value |
|---|---:|
| Rich-feature top-1 | 0.5075 |
| Repeat-last | 0.5075 |
| Random-hit | 0.2918 |
| Mean game delta vs repeat-last | +0.0000 |
| Game W/T/L vs repeat-last | 0/12/0 |
| Cluster bootstrap 95% | [+0.0000, +0.0000] |
| No-action-one-hot top-1 | 0.5075 |

## Decision

- Status: `kill`
- Reason: At least one repeat-last, game-cluster, seven-game, or action-one-hot ablation gate failed.

Official-public route-recovery ranking only. It is not a complete-game policy, hidden-score estimate, or authorization to train, integrate, push, run dev, or submit.

