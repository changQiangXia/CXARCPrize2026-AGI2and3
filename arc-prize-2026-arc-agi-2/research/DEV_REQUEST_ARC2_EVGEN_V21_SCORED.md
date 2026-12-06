# ARC2 Evgen V21 scored dev request

Recorded:

- UTC: `2026-10-30T11:51:00Z`
- UTC+8: `2026-10-30T19:51:00+08:00`

Status: waiting for explicit user approval. No kernel has been pushed.

## Candidate

- kernel: `intoxicatinglips/arc2-evgen-v21-scored`
- local package:
  `kaggle_kernels/candidate_arc2_evgen_v21_scored/`
- exact public source:
  `evgendvorkin/arc-2-2026-4-4-local-boyko-nvarc` version 21
- source public score: `32.64`
- packaged notebook SHA-256:
  `47b4c4705bae7a9ea7614421dadac32627b08f426878df32703e1bb35b810ade`
- source notebook SHA-256:
  `c8e0c2d3a44a958e6fcce61b17ec29dfdc5f76896b981898e6175e383b6659e2`

All 20 cell sources are byte-exact with scored v21. Current v22 has identical
cell sources but no public score, so it is not the canonical evidence source.

## Runtime request

One private, non-competition-rerun commit/dev run:

- GPU: `NvidiaL4`
- internet: disabled
- configured tasks: `0934a4d8,36a08778,981571dc,aa4ec2a5`
- source budget cap: 75 minutes
- recorded public four-task runtime: approximately 37 minutes
- no scoring submission

The currently reported Kaggle allowance is about two hours. One dev run should
fit, but there is insufficient safe headroom for an automatic retry.

## Pass criteria

- kernel reaches terminal `COMPLETE`;
- all four configured tasks execute;
- Pass A and, if time permits, Pass B produce candidate files;
- finalizer writes a complete 120-task / 172-output submission JSON;
- no traceback, OOM, timeout, mount error, or secret marker;
- `qwen_baseline_submission.json` and `astra_expert_diagnostics.json` exist;
- all `attempt_1` grids remain unchanged by the Astra expert;
- every `attempt_2` grid is rectangular, nonempty, at most `30x30`, and uses
  colors `0..9`;
- the local validator reproduces the archived dev outputs and passes the
  structural fail-closed checks.

## Explicit exclusions

- no competition scoring;
- no automatic retry after queueing or failure;
- no model/data upload;
- no public artifact;
- no assumption that the `32.64` public score is a hidden-score guarantee.

## Approval phrase

`批准 ARC2 Evgen V21 scored dev，1 pass，不 scoring`
