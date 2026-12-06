# ARC2 Koushik V1 exact dev request

Recorded:

- UTC: `2026-10-30T12:01:00Z`
- UTC+8: `2026-10-30T20:01:00+08:00`

Status: waiting for explicit user approval. No kernel has been pushed.

## Candidate

- kernel: `intoxicatinglips/arc2-koushik-v1-exact`
- local package:
  `kaggle_kernels/candidate_arc2_koushik_v1_exact/`
- exact public source: `koushikrudra/failed-in-aimo` version 1
- public score: `33.89`
- source notebook SHA-256:
  `f40f94946fe79b84f88099a3653ad64e5b7ca0be75f874cdc0a66460e853d1d4`
- packaged notebook SHA-256:
  `f49762fcfc2b3a4d14640d0dd4ed508e2a4b8d4b71724cee870f2e714cb30fd2`

## Why this is the current first choice

The current public-leaderboard snapshot has 3,532 teams.

| Historical score | Approximate rank interval | Top fraction |
|---|---:|---:|
| `33.89` | `142-146` | `4.13%` |
| current top-5% cutoff `33.06` | `173-189` | `5.35%` |
| v21 `32.64` | `199-251` | `7.11%` |

Thus the historical v1 score is inside the current top 5%, whereas v21 is
outside it. This is a snapshot comparison, not a hidden-score guarantee.

## Runtime contract

- exact source has nine notebook cells;
- four-task commit branch is built into `starter.py`;
- public commit run duration: `1,548.2` seconds, about `25.8` minutes;
- competition rerun budget: 12 hours minus a 10-minute write buffer;
- GPU: `NvidiaL4`;
- four workers, each attached to one visible L4 worker slot;
- model:
  `sorokin/qwen3_4b_grids15_sft139/Transformers/bfloat16/1`;
- internet disabled;
- per-task TTT starts from the public pretrained checkpoint; no foundation
  model is trained from scratch.

The four-worker dev may consume accelerated quota faster than a single-L4 run,
but the wall-clock request is much shorter than the V21 75-minute cap.

## Static gates

- all nine cell sources are exact;
- all embedded Python files compile;
- metadata attaches the exact competition, model, and Unsloth source;
- GPU enabled, internet disabled, package private;
- no direct competition-submit call or credential marker;
- push/dev/scoring authorization flags are all closed.

## Requested dev

One private commit/dev run:

1. execute the four configured tasks;
2. produce candidate archives under `/kaggle/inference_outputs`;
3. run the exact finalizer and write a complete 120-task / 172-output
   `submission.json`;
4. reach `COMPLETE` without traceback, OOM, timeout, mount error, or zero-score
   diagnostics;
5. do not submit to scoring.

Any retry after queueing or runtime failure requires new approval.

## Approval phrase

`批准 ARC2 Koushik v1 exact dev，1 pass，不 scoring`
