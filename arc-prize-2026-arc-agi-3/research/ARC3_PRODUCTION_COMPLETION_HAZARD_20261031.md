# ARC3 Production Completion Hazard

Recorded: `2026-10-31T05:53:53.050792+00:00`

## Data

- Event files: `231`
- Raw samples: `1600`
- Evaluated samples: `1600`
- Positive rate: `0.8569`

## Game-disjoint OOF

| Metric | Value |
|---|---:|
| Baseline AUC | 0.7024 |
| Rich AUC | 0.4814 |
| AUC delta | -0.2209 |
| Game W/T/L | 3/1/11 |
| Cluster bootstrap 95% | [-0.2336, -0.0166] |

## Decision

- Status: `kill`
- Reason: At least one AUC, game-improvement, or cluster gate failed.

Observational public production survival analysis only. It is not a causal scheduler result, hidden-score estimate, or authorization to integrate a candidate, push, run dev, or submit.

