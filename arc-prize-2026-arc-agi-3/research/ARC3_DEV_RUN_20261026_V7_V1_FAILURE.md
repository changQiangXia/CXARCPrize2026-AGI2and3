# ARC3 Stage-0 Dev Failure: Control v7 / Treatment v1

Recorded: `2026-10-26T15:45:00Z`

## Scope

The user approved one matched `dev_default_10` Stage-0 pass:

- control: `intoxicatinglips/arc3-agi-boys-cache-safe-playbook` v7;
- treatment: `intoxicatinglips/arc3-agi-boys-cache-safe-noop-guard` v1.

No competition scoring submission was made.

## Result

Both kernels reached Kaggle worker execution and then failed in the early
startup preflight:

```text
RuntimeError: nvidia-smi failed during startup preflight:
```

The stderr was empty in both logs.

Failure timing:

- control: failure at approximately `15-21s`;
- treatment: failure at approximately `15-21s`.

The logs show that the notebook had only reached:

- input path resolution;
- harness patch application;
- `TRUE_SUBMISSION=False`;
- startup preflight.

No model installation, SGLang launch, model loading, game action, evidence
store, or effect-loop execution occurred.

## Classification

This is a runtime GPU-visibility / preflight failure, not candidate behavior:

- both arms failed identically;
- the `nvidia-smi` subprocess returned nonzero;
- stderr was empty, so the existing error message did not capture the
  underlying driver/runtime diagnostic;
- no scoring side effect occurred.

The earlier lightweight RTX diagnostic had run on two T4s despite requesting
RTX PRO 6000. This run did not silently fall back to T4; it failed before any
valid accelerator was observable.

## Artifacts

- control log:
  `remote_outputs/arc3_agi_boys_cache_safe_v7_error/arc3-agi-boys-cache-safe-playbook.log`
- control preflight:
  `remote_outputs/arc3_agi_boys_cache_safe_v7_error/startup_preflight.json`
- treatment log:
  `remote_outputs/arc3_agi_boys_cache_safe_noop_guard_v1_error/arc3-agi-boys-cache-safe-noop-guard.log`
- treatment preflight:
  `remote_outputs/arc3_agi_boys_cache_safe_noop_guard_v1_error/startup_preflight.json`

## Next-action policy

Do not re-push merely to clear a presumed cache. A further dev attempt should
be made only after a separate GPU admission/visibility check confirms an RTX
PRO 6000-capable worker. No scoring submission is authorized by this failure.
