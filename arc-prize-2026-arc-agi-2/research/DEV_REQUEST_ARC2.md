# ARC-AGI-2 Candidate Dev Request

Status: version 1 and version 2 were rejected. The v2 GPU inference and
selection logic worked; only a parent-process environment-variable lookup in
the new dev guard failed after inference. The corrected notebook is ready for a
v3 dev rerun, but v3 has not been pushed without new approval.

- Pushed at: `2026-10-22T19:04:19Z`
- Kernel: `intoxicatinglips/arc2-nvarc-adaptive-candidate`
- Rejected version: `1`
- Rejected version: `2`
- Corrected version: `3`
- Version 3 pushed: `2026-10-23T17:15:16Z`
- Version 3 terminal status: `KernelWorkerStatus.COMPLETE`
- Version 3 artifact audit: passed
- Competition submission after explicit user approval: ref `57568963`,
  status `PENDING`, submitted `2026-10-23T18:05:50Z`.
- Receipt: `research/submission_receipt_57568963.json`.

Submission constraint: ARC-AGI-2 has one competition-submission slot per day.
The user authorized exactly one submission only after the v2 dev artifacts pass
the fail-closed audit below.

## Version 1 rejection

Version 1 reached `COMPLETE` and produced structurally valid fallback JSON, but
it did not exercise adaptive inference. Its dev deadline was only 32 minutes,
while model startup consumed about 50 minutes. The workers reached the deadline
before training any of the four tasks.

Observed result:

- trained tasks: `0`
- selected adaptive outputs: `0`
- fallback outputs: `172`
- local replay of the downloaded submission: `0.00%`

The rejected audit is stored at `research/ARC2_DEV_V1_REJECTED.json`. Version 1
must not be submitted.

## Version 2 correction

- Dev budget increased from 32 minutes to 4 hours.
- Inference outputs moved to `/kaggle/working/inference_outputs`, which is
  retained in downloaded kernel output.
- The notebook now fails closed if the output directory is missing, no adaptive
  candidate is selected, or candidates appear outside the configured four
  tasks.
- The selection manifest now records every selected output key, the commit task
  list, the inference directory, and whether the run is a competition rerun.
- Regression tests are in `tests/test_arc2_dev_runtime.py`.
- Artifact audit is in `src/validate_arc2_dev_output.py`.

## Version 2 failure and local salvage

Version 2 fixed the original timing problem. All four configured tasks trained,
the starter reached `4/4`, and inference produced five ready outputs. The
notebook then failed only because the new dev guard read
`os.environ["ARC_COMMIT_TASKS"]` from the parent notebook process, while that
variable had been supplied only to the starter subprocess.

Observed terminal error:

```text
KeyError: 'ARC_COMMIT_TASKS'
```

No model, CUDA, memory, or inference error occurred. The failed kernel's
candidate files were downloaded and the exact selection path was replayed
locally without another GPU run:

- selected outputs: `5`
- selected keys: `0934a4d8_0`, `36a08778_0`, `36a08778_1`,
  `981571dc_0`, `aa4ec2a5_0`
- fallback outputs: `167`
- known dev-correct outputs reproduced: all four
- local task-weighted replay: `3.0` task units (`2.5%`)
- local replay valid: `true`

Replay command:

```bash
conda run -n kaggle python src/replay_arc2_dev_outputs.py \
  remote_outputs/arc2_candidate_dev_v2 --input-dir input
```

Report:
`remote_outputs/arc2_candidate_dev_v2/local_replay/selection_manifest.json`

The corrected notebook sets `ARC_COMMIT_TASKS` in the parent process before
calling the starter. The `25/25` regression suite passes, and static readiness
passes in `research/CANDIDATE_VALIDATION_RUNTIME_V3.json`. The user approved
one additional dev rerun, and version 3 was pushed without a competition
submission.

Corrected notebook SHA-256:
`d009f9f4b23677521e784c92264f177b35e490d2fc3313975f61190291dbef57`

## Candidate

- Kernel: `intoxicatinglips/arc2-nvarc-adaptive-candidate`
- Notebook:
  `kaggle_kernels/candidate_nvarc_adaptive/candidate_nvarc_adaptive.ipynb`
- Notebook SHA-256:
  `8ae5d70f75bbd86ef8144e22fee9880f15dd1d389bd10242b1d5df61a6eaaf80`
- Metadata SHA-256:
  `91da96edb74d7814fe34c4c583bb80560bb40acd806eb2fbe5901a115e43e27d`
- Private, internet-disabled, GPU, source checkpoint fixed, no competition
  submission call.

## Local evidence currently complete

- `25/25` local unit tests pass in the `kaggle` environment.
- Static readiness passes, including fallback/schema checks.
- Hidden-set schema smoke: `240` tasks / `259` outputs; task IDs and output
  counts match the sample submission.
- Full 120-task evaluation is complete: A `120/120`, B tail `100/100`.
- Full local selected score: `26.944%` at the default selection setting;
  post-hoc sensitivity reaches `27.361%`.
- Selected candidate coverage is `164/172`; the other 8 outputs use fallback,
  and none of those fallback outputs is correct.

## Requested dev run after local evidence is frozen

One private non-competition-rerun Kaggle kernel run on the standard
`NvidiaL4` configuration, using the notebook's non-RERUN branch and a short
four-task integration check. The purpose is only to verify the exact Kaggle
model/runtime/selection integration that cannot be reproduced on the local
server.

Pass criteria:

- kernel reaches a terminal `COMPLETE` status;
- all four configured tasks train;
- at least one nonempty adaptive candidate is selected;
- every selected task belongs to the configured four-task probe;
- the configured evaluation tasks produce a parseable submission JSON;
- no secret, OOM, or unexpected traceback;
- selected and fallback outputs partition the expected 172 output keys;
- all 120 tasks and 172 outputs pass grid-shape checks;
- local replay reproduces the four known dev outputs:
  `36a08778_0`, `36a08778_1`, `981571dc_0`, `aa4ec2a5_0`;
- local replay reaches at least `3.0` task units (`2.5%`);
- no competition submission is created.

```bash
python src/validate_arc2_dev_output.py \
  remote_outputs/arc2_candidate_dev_v2
```

Every criterion passed, and the user explicitly approved the single ARC2
competition submission. No retry is allowed after the daily slot is consumed.

## Version 3 pass result

The corrected dev completed successfully and passed the full fail-closed audit:

- terminal status: `COMPLETE`;
- all four tasks trained;
- selected outputs: `5`;
- fallback outputs: `167`;
- submission shape: `120` tasks / `172` outputs;
- every attempt is a valid nonempty grid;
- no worker fatal, traceback, selection failure, benchmark failure, timeout, or
  OOM marker;
- all four known dev-correct outputs reproduced;
- task-weighted replay: `3.0` task units (`2.5%`);
- audit result: `valid=true`.

Artifacts:

- output:
  `remote_outputs/arc2_candidate_dev_v3/`;
- audit:
  `research/ARC2_DEV_V3_AUDIT.json`;
- submission SHA-256:
  `b0b3f0885b62ca06e6871961875d6fed969ce8fee05c4052a0047c855a83fc46`;
- selection-manifest SHA-256:
  `96a7ad3418dd4a08ce0311a7dccaac00c0f84fdf7008efc9098e32fff1a7fd3f`.
