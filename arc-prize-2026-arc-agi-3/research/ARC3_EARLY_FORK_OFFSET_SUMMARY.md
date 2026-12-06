# ARC-AGI-3 Early-Fork Offset Summary

Created: `2026-10-24T21:03:40.192092+00:00`

Corrected comparison: strategy probes are computed before modality arbitration mutates the action-effect object.

| Offset | Checkpoints | Current rank-1 | Fork rank-1 | Delta | Bootstrap lower | Any delta | Tufa trigger rate |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 2 | 177 | 0.333 | 0.339 | +0.006 | -0.023 | +0.000 | 1.000 |
| 4 | 172 | 0.250 | 0.320 | +0.070 | +0.017 | +0.006 | 1.000 |
| 6 | 163 | 0.190 | 0.294 | +0.104 | +0.032 | +0.037 | 0.984 |
| 8 | 153 | 0.209 | 0.379 | +0.170 | +0.081 | +0.072 | 0.972 |
| 10 | 145 | 0.276 | 0.421 | +0.145 | +0.038 | +0.069 | 0.914 |
| 12 | 138 | 0.203 | 0.312 | +0.109 | +0.015 | +0.014 | 0.898 |

## Decision

Select offset 8. It has the strongest rank-1 canonical-state gain among tested early offsets and retains a positive paired bootstrap lower bound. Offset 10 is an available sensitivity check, while offset 2 is rejected because its lower bound is negative.
