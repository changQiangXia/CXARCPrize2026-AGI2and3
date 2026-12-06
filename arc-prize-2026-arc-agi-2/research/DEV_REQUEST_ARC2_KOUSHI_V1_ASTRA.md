# ARC2 Koushik V1 + Astra dev request

Recorded:

- UTC: `2026-10-30T12:03:00Z`
- UTC+8: `2026-10-30T20:03:00+08:00`

Status: waiting for explicit user approval. No kernel has been pushed.

## Candidate

- kernel: `intoxicatinglips/arc2-koushik-v1-astra-expert`
- local package:
  `kaggle_kernels/candidate_arc2_koushik_v1_astra_expert/`
- exact control:
  `candidate_arc2_koushik_v1_exact`
- control public score: `33.89`
- treatment notebook SHA-256:
  `1fa14a27bfe1aa4dcf930cb925b2da4fee8c68a7297317e9b1de81a8f970d7a6`
- control notebook SHA-256:
  `f49762fcfc2b3a4d14640d0dd4ed508e2a4b8d4b71724cee870f2e714cb30fd2`

## Single treatment

The treatment preserves the seven pre-expert Koushik cells exactly and appends:

- `arc2_d4_tools.py`;
- `candidate_solver.py`;
- `astra_bridge.py`;
- one finalizer extension that runs the CPU expert after the baseline
  submission has already been written.

Invariants:

- `attempt_1` never changes;
- only `attempt_2` can be replaced;
- every replacement requires a unique D4 model that reproduces every
  demonstration and passes leave-one-out checks;
- context confidence gate must pass;
- 300-second CPU cap;
- any expert exception reverts to the untouched neural submission.
- a synthetic finalizer execution test verifies that Astra's updated
  `attempt_2` is actually persisted after the baseline file handle closes.
- a second synthetic execution test verifies the fail-open baseline path.
- full ARC2 regression: `27 passed`.
- local exact v1 four-task dev panel completed: neural base `3/4`,
  Astra `4/4`, zero losses, `attempt_1` unchanged;
- promoted output is `0934a4d8:0`.
- audit: `research/ARC2_KOUSHI_V1_LOCAL_DEV4_AUDIT.json`.

## Evidence

Local 120-task paired audit:

- before: `26.944%`, 29 fully solved tasks;
- after: `27.778%`, 30 fully solved tasks;
- delta: `+0.833` point;
- gained `0934a4d8_0`;
- lost no outputs.

Replication:

- public seed 0: `+0.833`, no losses;
- public seed 1: `+0.833`, no losses.

The four dev tasks include `0934a4d8`, so this run can verify real expert
activation rather than only package integrity.

## Dev request

One private commit/dev run:

- four configured tasks;
- exact Koushik v1 neural runner;
- approximately 26 minutes on the historical public commit run;
- pinned public BYOD image
  `gcr.io/kaggle-private-byod/python@sha256:320043e...`;
- no scoring submission.

Pass criteria:

- terminal `COMPLETE`;
- all four tasks execute;
- complete 120-task / 172-output submission JSON;
- `qwen_baseline_submission.json` exists;
- `astra_expert_diagnostics.json` exists;
- expert status is `ok:*`, not `fail_open`;
- `0934a4d8:0` is listed as promoted;
- every `attempt_1` equals the baseline;
- all output grids pass shape/color validation;
- no traceback, OOM, timeout, mount error, or zero-score diagnostic;
- no competition submit call.

Any queue retry requires new approval.

## Approval phrase

`批准 ARC2 Koushik v1 + Astra dev，1 pass，不 scoring`
