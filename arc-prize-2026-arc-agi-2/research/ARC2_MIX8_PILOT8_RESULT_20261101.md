# ARC2 MIX8 adapter eight-task pilot

Recorded:

- UTC: `2026-11-01T12:08:00Z`
- UTC+8: `2026-11-01T20:08:00+08:00`

Status: `reject_mix8_adapter_after_pilot`

## Artifact

- adapter:
  `/root/arc2_artifacts/models/arc2_nabidnur_holdout760_d4_mix8_steps2000_rank256`;
- SHA-256:
  `047c880e32415d48ff718573b68a81a1af2288072f5c0cf2009c063d94e48b43`;
- parameters: `528,564,224`;
- training loss: `0.047156`.

## Matched pilot

The fixed eight-task cached-control pilot completed all tasks with no timeouts.

| Arm | Score | Solved | Loss |
| --- | ---: | ---: | --- |
| frozen control | `22.9167` | 3/12 | none |
| raw treatment | `16.6667` | 2/12 | `8e5c0c38_1` |
| strict anchored rank-2 + full-support freeze | `22.9167` | 3/12 | none |
| rank-3 near-miss shadow | `22.9167` | 3/12 | none |

The strict selector avoided the regression but also produced no new exact
output. The mix8 representation therefore has no demonstrated gain on the
screening panel and is rejected before 24/32-task confirmation.

No Kaggle API action, kernel push, dev run, dataset upload, or scoring
submission was performed.
