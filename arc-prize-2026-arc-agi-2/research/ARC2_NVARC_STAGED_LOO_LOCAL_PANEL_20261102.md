# Source-bound NVARC staged LOO local panel

Recorded:

- UTC: `2026-11-02T00:34:28Z`
- UTC+8: `2026-11-02T08:34:28+08:00`

Status: `local_finalist_needs_remote_approval`

## Control

The matched NVARC control candidate pool uses the exact source embedded in
`candidate_nvarc_adaptive`:

- source notebook SHA-256:
  `d009f9f4b23677521e784c92264f177b35e490d2fc3313975f61190291dbef57`;
- rank-fusion task-normalized score: `25.0`;
- solved control output: `eee78d87_0`.

## Candidate

`kaggle_kernels/candidate_arc2_nvarc_staged_loo/`

The candidate adds:

- 128 ordinary task-TTT steps;
- 24 leave-one-demonstration-out continuation steps;
- LOO learning rate `1e-5`;
- stable CRC32 scoring-augmentation seed;
- unconditional staged-LOO activation inside the candidate;
- Pacer tail enabled by default.

Candidate hashes:

- notebook:
  `75f082a7d272220d33656a36e5241b8237ea609aeadb770ec1219817be37eb38`;
- metadata:
  `9ee2b8f42ebb8ed771603eddfdbf2bedbf10b120c4e0760809431d60f559e12e`;
- manifest:
  `6216e0e21e90b8acb2324443bbb6250d3abc7d43186733eec5359e7e1ffda909`;
- notebook size: `106,981` bytes.

## Local runs

Both runs use the same four-task gain/preservation panel and rank-fusion
selection.

| Run | Score / 100 | Exact outputs | Selected losses |
| --- | ---: | --- | ---: |
| control | `25` | `eee78d87_0` | - |
| staged A-only | `75` | `31f7f899_0`, `8f3a5a89_0`, `eee78d87_0` | `0` |
| staged with Pacer tails | `75` | `8f3a5a89_0`, `800d221b_0`, `eee78d87_0` | `0` |

The two staged runs expose complementary exact outputs, but each individual
run clears the no-loss gate and gains two outputs over control.

The tail-enabled run scheduled B tails for `800d221b` and `eee78d87`.
`31f7f899` was not scheduled a tail in that run and its truth was absent from
the primary candidate pool. This is a remaining stochastic/scheduler risk.

## Decision

Keep this source-bound candidate as the current local finalist candidate. It
is materially better evidenced than the old Koushik staged package because
the candidate source, stable seed, staging activation and local control now
match.

Do not push dev or scoring without explicit user approval. The next gate is
remote dev on the three output classes that matter:

- `31f7f899`;
- `800d221b`;
- `eee78d87`.

No Kaggle action was taken by this experiment.
