# ARC3 Short-Horizon Route Recovery

Recorded: `2026-10-31T05:36:24.064994+00:00`

## Protocol

- Offsets: `[2]`
- Candidate recovery budget: `2` extra primitive actions
- Future route window: `8` actions
- Game-disjoint folds: `5`
- MDE: `0.050` absolute top-1

## Data

- Groups: `67`
- Candidates: `307`
- Positive candidates: `90`

## OOF result

| Metric | Value |
|---|---:|
| Top-1 recovery hit | 0.4776 |
| Random-hit | 0.2918 |
| Repeat-last top-1 | 0.5075 |
| Mean game delta | +0.1777 |
| Game W/T/L | 9/1/2 |
| Cluster bootstrap 95% | [+0.0659, +0.2875] |
| No-action-one-hot ablation top-1 | 0.5075 |

## Decision

- Status: `kill`
- Reason: At least one preregistered OOF gate failed. The repeat-last guard is mandatory: a model above random but below repeat-last is not actionable.

Official-public route-recovery pilot only. It is not a complete-game policy, hidden-score estimate, or authorization to train an adapter or request dev.

