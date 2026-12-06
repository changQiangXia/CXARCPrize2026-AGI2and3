# ARC2 D4 LOO adapter eight-task pilot

Recorded:

- UTC: `2026-11-01T13:40:00Z`
- UTC+8: `2026-11-01T21:40:00+08:00`

Status: `reject_loo_adapter_after_pilot`

## Artifact

- adapter:
  `/root/arc2_artifacts/models/arc2_d4_loo_holdout760_steps2000_rank256`;
- dataset rows: `19,719`;
- training loss: `0.0516415`;
- adapter SHA-256:
  `005fe2654d5d5e2fc126f7da995c7fb78e3086dafc1a43e925927b1245693541`.

## Matched pilot

All eight tasks completed with no timeouts.

| Arm | Score | Solved | Loss |
| --- | ---: | ---: | --- |
| frozen control | `22.9167` | 3/12 | none |
| raw treatment | `16.6667` | 2/12 | `8e5c0c38_1` |
| strict anchored rank-2 + full-support freeze | `22.9167` | 3/12 | none |
| rank-3 near-miss shadow | `22.9167` | 3/12 | none |

The adapter changes the loss objective, but its raw candidate selection
regresses. The strict selector preserves the control but produces no new exact
output, so there is no evidence for a promotable gain.

No Kaggle API action, kernel push, dev run, dataset upload, or scoring
submission was performed.
