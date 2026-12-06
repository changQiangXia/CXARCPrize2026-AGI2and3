# ARC2 highest-public finalist

Recorded:

- UTC: `2026-10-30T12:06:00Z`
- UTC+8: `2026-10-30T20:06:00+08:00`

## Leaderboard snapshot

A single read-only leaderboard snapshot was downloaded at
`2026-10-30T11:58:23Z`.

- teams: `3,532`;
- best public score: `88.06`;
- median: `29.31`;
- top-5% cutoff: about `33.06`;
- target public score `33.89`: rank interval `142-146`, top `4.13%`;
- V21 public score `32.64`: rank interval `199-251`, top `7.11%`.

The archive remains under
`research/leaderboard_snapshots/arc-prize-2026-arc-agi-2.zip`.

## Scored public source

`koushikrudra/failed-in-aimo` version 1:

- public score: `33.89`;
- status: `COMPLETE`;
- nine notebook cells;
- exact source SHA-256:
  `f40f94946fe79b84f88099a3653ad64e5b7ca0be75f874cdc0a66460e853d1d4`;
- source model:
  `sorokin/qwen3_4b_grids15_sft139/Transformers/bfloat16/1`;
- exact public BYOD image:
  `gcr.io/kaggle-private-byod/python@sha256:320043e14c68293f1c946585b9257123385205a58af4b94b17d31868cae4e868`;
- recorded commit duration: `1,548.2s`, about 25.8 minutes;
- four-task non-rerun branch and 12-hour hidden rerun path are already part of
  the source.

Version 2 is `CANCEL_ACKNOWLEDGED` and has no score, so it is excluded.

## Exact control

- candidate:
  `kaggle_kernels/candidate_arc2_koushik_v1_exact/`;
- proposed kernel: `intoxicatinglips/arc2-koushik-v1-exact`;
- packaged notebook SHA-256:
  `f49762fcfc2b3a4d14640d0dd4ed508e2a4b8d4b71724cee870f2e714cb30fd2`;
- all nine cell sources are exact;
- embedded modules and plain Python cells compile;
- validator passes.

## Private treatment

- candidate:
  `kaggle_kernels/candidate_arc2_koushik_v1_astra_expert/`;
- proposed kernel:
  `intoxicatinglips/arc2-koushik-v1-astra-expert`;
- control's seven pre-expert cells are unchanged;
- exactly three Astra modules are inserted;
- finalizer changes only `attempt_2`;
- failure path reverts to the exact baseline submission;
- treatment notebook SHA-256:
  `1fa14a27bfe1aa4dcf930cb925b2da4fee8c68a7297317e9b1de81a8f970d7a6`.

Local expert evidence:

- 120-task paired delta: `+0.833` point;
- gained `0934a4d8_0`;
- zero output losses;
- same result under four-task dev replay;
- two public seed archives reproduce `+0.833` with zero losses.

## Finalizer execution tests

Two synthetic execution tests now cover the treatment finalizer:

1. success path: the Astra `attempt_2` is persisted after the baseline file
   handle closes;
2. fail-open path: a synthetic exception leaves the exact baseline submission
   unchanged.

These tests caught and fixed a real indentation/file-handle persistence bug.

## Local four-task dev panel

The exact checkpoint is present locally. A serial, one-GPU reproduction of all
four dev tasks completed with the original v1 TTT configuration.

- first-run log:
  `logs/arc2_koushik_v1_0934a4d8_20261030.log`;
- remaining-three log:
  `logs/arc2_koushik_v1_remaining3_20261030.log`;
- repaired finalizer-only log:
  `logs/arc2_koushik_v1_0934a4d8_finalizer_retry.log`;
- output root:
  `kaggle_kernels/candidate_arc2_koushik_v1_astra_expert/local_work/`;
- no parallel training;
- no Kaggle kernel or scoring action.

Observed result:

- neural baseline: `3/4`, `4/5` test outputs;
- Astra treatment: `4/4`, `5/5` test outputs;
- promoted: `0934a4d8:0`;
- lost outputs: none;
- `attempt_1` unchanged for every output;
- complete task/output counts and valid grid schema;
- audit:
  `research/ARC2_KOUSHI_V1_LOCAL_DEV4_AUDIT.json`.

`36a08778` and `981571dc` each reproduced both/their corresponding correct
outputs; `aa4ec2a5` also reproduced correctly. The only gained output was the
expert-reconstructed `0934a4d8_0`. The local helper benchmark hit an
empty-correct array on the first one-task run, so the treatment finalizer now
catches that non-rerun diagnostic failure. The hidden rerun branch remains
unchanged.

The local run is a mechanism and integration check. It is not a hidden-score
estimate.
