# ARC-AGI-3 v9 Targeted Boundary Revalidation

Pushed:

- UTC: `2026-10-22T05:33:06Z`
- UTC+8: `2026-10-22T13:33:06+08:00`

Kernel:

- ID: `intoxicatinglips/arc3-duck-d-prime-candidate`
- Version: `9`
- Notebook SHA-256:
  `15baefcc1fb68a6460789b8fe7e5e7817a890c279b582ab7504348c499c8b684`

Scope:

- `g50t` only;
- 1800 seconds;
- outer concurrency 1;
- internal gate 10;
- gate diagnostics enabled;
- stagnation interventions disabled;
- no competition submission.

Purpose: determine whether v8's zero-action `g50t` outcome was caused by the
1200-second dev boundary rather than a candidate/runtime failure.

## Verification

- [x] Kernel terminal status: `KernelWorkerStatus.COMPLETE`.
- [x] Outputs downloaded to
  `remote_outputs/candidate_duck_dprime_v9/`.
- [x] Benchmark and event stream are present and parseable.
- [x] At least one environment action was executed.
- [x] No candidate exception or OOM was found.
- [x] The v9 dev run itself created no competition submission.

## Result

The 1200-second boundary explanation is confirmed for the original `g50t`
zero-action symptom:

- Benchmark wall clock: `1800.124` seconds.
- State at the slice boundary: `gave_up`.
- Levels completed: `1`.
- Final RHAE: `1.8628747795414462`.
- History events: `193` (`RESET`, then `191` environment actions, plus one
  automatic `RESET` after a death).
- First action: `RESET`.
- First environment action: `ACTION4`.
- Action mix: `ACTION1=43`, `ACTION2=52`, `ACTION3=37`, `ACTION4=48`,
  `ACTION5=11`.
- Actions per level: `[108, 85, 0, 0, 0, 0, 0]`.
- Generated tokens: `261777`.

The event artifact contains `265` events: `1` initial event, `193` action
events, and `71` analysis events. `prompt.log` contains real model requests and
responses. The final model request timed out while the solver was yielding
control at the end of the fixed window. This is an expected time-boundary
termination, not a kernel exception.

Remote output enumeration for kernel version `9` also confirms that
`submission.parquet` was published. The earlier one-shot output download hit an
`IncompleteRead`, but the benchmark, event stream, prompt log, diagnostics, and
supporting artifacts required for this revalidation are complete.

## Submission attempts

ARC-AGI-3 permits only one competition submission per day. The failed 400
request was not retried blindly; the corrected request was rejected by the
server-side quota preflight. No further attempt is authorized by this document.

Recorded at:

- UTC: `2026-10-22T06:54:17Z`
- UTC+8: `2026-10-22T14:54:17+08:00`

No competition submission was accepted.

1. A code-submission request without `-f submission.parquet` returned HTTP
   `400 Bad Request` from `CreateCodeSubmission`. A read-only submission-list
   check immediately afterward returned `No submissions found`, so the failed
   request did not create a submission.
2. A corrected request naming the published output with
   `-f submission.parquet` was rejected by the Kaggle quota preflight with
   `0 submissions remaining today`. No submission ref or status was returned.

Do not retry blindly. The next attempt requires a confirmed available daily
slot and should submit the already verified v9 output through:

```bash
conda run -n kaggle kaggle competitions submit \
  arc-prize-2026-arc-agi-3 \
  -k intoxicatinglips/arc3-duck-d-prime-candidate \
  -v 9 \
  -f submission.parquet \
  -m "v9 g50t boundary revalidation"
```
