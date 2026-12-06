# ARC3 Top3 Prior Pass-0 Adoption Audit

Created: `2026-10-25T10:34:57.663969+00:00`

Observed pass-0 behavior only. Matching the model's first action is not adoption, causality, goal progress, or hidden RHAE.

- Runs: `25`
- Games: `25`
- Transitions: `3720`

| Gate | Injections | Games | Control first | Top1 | Top3 | Top3 effective |
|---:|---:|---:|---:|---:|---:|---:|
| 0 | 10 | 8 | 7 | 1 (14.3%) | 6 (85.7%) | 5 (83.3%) |
| 10 | 9 | 7 | 7 | 1 (14.3%) | 6 (85.7%) | 5 (83.3%) |
| 20 | 8 | 6 | 6 | 0 (0.0%) | 5 (83.3%) | 4 (80.0%) |
| 30 | 7 | 5 | 6 | 0 (0.0%) | 5 (83.3%) | 4 (80.0%) |
| 40 | 7 | 5 | 6 | 0 (0.0%) | 5 (83.3%) | 4 (80.0%) |
| 60 | 6 | 4 | 6 | 0 (0.0%) | 5 (83.3%) | 4 (80.0%) |

## Decision

On model pass-0 traces the 30-observation gate creates few eligible level starts, but those starts concentrate on deeper levels where RHAE weight is higher. Top3 matching exceeds top1, supporting a candidate set rather than a forced action.

- Selected gate: `30`
- Eligible level starts: `7`
- Games with an eligible prior: `5`
- Top3 match rate: `83.3%`
- Top1 match rate: `0.0%`

The gate remains a matched-test parameter, not a tuned score recipe.
