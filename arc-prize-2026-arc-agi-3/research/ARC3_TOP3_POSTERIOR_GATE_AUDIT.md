# ARC3 Top3 Posterior Gate Audit

Created: `2026-10-25T12:25:08.237142+00:00`

Observed public and memory-dev trajectories only. Matching the model's first action is not adoption, causality, or hidden RHAE.

## public_tufa

- Runs: `25`
- Games: `25`
- Transitions: `3720`
- Ungated injections: `7`

| Threshold | Injections | Games | Top3 hits | Top3 rate |
|---:|---:|---:|---:|---:|
| 0.5 | 7 | 5 | 5 | 83.3% |
| 0.6 | 7 | 5 | 5 | 83.3% |
| 0.7 | 7 | 5 | 5 | 83.3% |
| 0.75 | 7 | 5 | 5 | 83.3% |
| 0.8 | 6 | 4 | 5 | 83.3% |
| 0.85 | 5 | 4 | 4 | 80.0% |

## memory_off_v1

- Runs: `10`
- Games: `10`
- Transitions: `1474`
- Ungated injections: `14`

| Threshold | Injections | Games | Top3 hits | Top3 rate |
|---:|---:|---:|---:|---:|
| 0.5 | 14 | 5 | 12 | 100.0% |
| 0.6 | 14 | 5 | 12 | 100.0% |
| 0.7 | 14 | 5 | 12 | 100.0% |
| 0.75 | 14 | 5 | 12 | 100.0% |
| 0.8 | 11 | 5 | 9 | 100.0% |
| 0.85 | 9 | 4 | 7 | 100.0% |

## memory_on_v6

- Runs: `10`
- Games: `10`
- Transitions: `1500`
- Ungated injections: `15`

| Threshold | Injections | Games | Top3 hits | Top3 rate |
|---:|---:|---:|---:|---:|
| 0.5 | 15 | 5 | 11 | 78.6% |
| 0.6 | 15 | 5 | 11 | 78.6% |
| 0.7 | 15 | 5 | 11 | 78.6% |
| 0.75 | 15 | 5 | 11 | 78.6% |
| 0.8 | 12 | 5 | 9 | 81.8% |
| 0.85 | 7 | 3 | 7 | 100.0% |

## Decision

Selected posterior threshold: `0.8`.

The 0.8 gate preserves almost all observed top3 hits while removing lower-confidence injections. It is a safety gate, not a score-promotion claim.
