# ARC-AGI-3 Hypothesis-Probe Trigger Audit

Source: public Tufa Duck `example-run` benchmark.

- Benchmark SHA-256: `95ad9c4f98fe65b5639f86221a13164420b6cba75b85777eb323403bc8c371d4`
- Runs: `500`
- Games: `25`
- Observed levels: `806`
- Completed / incomplete: `309` / `497`
- Total actions: `68682`

## No-progress checkpoint frequency

| First trigger | Repeat | Triggers | On completed | On incomplete | Runs triggered | Trigger/run | Incomplete share |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 40 | 180 | 563 | 104 | 459 | 464 | 1.126 | 0.815 |
| 50 | 180 | 515 | 79 | 436 | 445 | 1.030 | 0.847 |
| 60 | 180 | 464 | 60 | 404 | 412 | 0.928 | 0.871 |
| 90 | 180 | 335 | 26 | 309 | 311 | 0.670 | 0.922 |
| 120 | 180 | 235 | 11 | 224 | 223 | 0.470 | 0.953 |
| 150 | 180 | 146 | 4 | 142 | 137 | 0.292 | 0.973 |
| 180 | 180 | 93 | 2 | 91 | 87 | 0.186 | 0.978 |
| 240 | 180 | 34 | 1 | 33 | 32 | 0.068 | 0.971 |

## P0 event sanity

- Event files: `25`
- Actions: `3720`
- Board-changing actions: `3201`
- Direct no-ops: `519`
- Level transitions: `17`

## Current memory-dev trigger coverage

- Games: `10`
- Context drains: `13`

| First trigger | Triggers | On completed | On incomplete | Games triggered | Trigger/game | Next batch >1 |
|---:|---:|---:|---:|---:|---:|---:|
| 40 | 2 | 2 | 0 | 2 | 0.200 | 2 |
| 50 | 1 | 1 | 0 | 1 | 0.100 | 1 |
| 60 | 0 | 0 | 0 | 0 | 0.000 | 0 |
| 90 | 0 | 0 | 0 | 0 | 0.000 | 0 |
| 120 | 0 | 0 | 0 | 0 | 0.000 | 0 |
| 150 | 0 | 0 | 0 | 0 | 0.000 | 0 |
| 180 | 0 | 0 | 0 | 0 | 0.000 | 0 |
| 240 | 0 | 0 | 0 | 0 | 0.000 | 0 |

The selected 60-action threshold executes the no-progress path in the current short dev while staying near one trigger per run on the public corpus. Context-drain triggers provide additional coverage. This is supporting evidence for observability, not a score-lift claim.
