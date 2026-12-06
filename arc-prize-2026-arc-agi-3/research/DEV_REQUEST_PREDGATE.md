# ARC3 Prediction-Gate Dev Request

Status: local candidate is ready; remote dev has not been pushed.

## Purpose

Validate the production TAAF prediction gate on the exact RTX PRO 6000 runtime.
This is an integration and compliance check, not a score comparison.

Questions:

1. Does the patched sandbox install before the first model request?
2. Does the open-weight model follow `action(actions, predictions=[...])`?
3. Do malformed predictions consume zero environment actions?
4. Does the first mismatch truncate the remaining batch?
5. Are per-step grades and aggregate metrics persisted?
6. Does every selected game still produce environment actions?

## Candidate

- Kernel:
  `intoxicatinglips/arc3-franzen-memory-predgate-candidate`
- Directory:
  `kaggle_kernels/candidate_duck_memory_predgate/`
- Notebook SHA-256:
  `c8e3d077c589b3adf65c4f515055448b0ddaed20db99158290dc65534b4a1966`
- Gate module SHA-256:
  `463591183e7066bb67f8855a5f7be30a38f2d830af2e8c301dceb8f43444907d`
- Static readiness:
  `research/ARC3_PREDGATE_CANDIDATE_READINESS.json`
- Coverage: `102/102` local tests pass.

Runtime:

- private;
- internet disabled;
- RTX PRO 6000;
- exact non-RERUN 10-game dev branch from the frozen base;
- one pass;
- existing per-game dev budget;
- no competition submission.

## Required Artifacts

- `prediction_gate_status.json` with `installed=true`;
- `prediction_gate_metrics.json`;
- `prediction_gate_self_test.json` with all four canaries passing;
- ten `*_events.jsonl` files;
- ten `*_requests.jsonl` files;
- `benchmark.json`;
- normal kernel completion log.

## Pass Criteria

1. Kernel reaches `KernelWorkerStatus.COMPLETE`.
2. Prediction gate status reports installed and enabled.
3. Every one of the 10 games has at least one environment action.
4. At least 90% of executed action steps have a successful prediction in this
   smoke run. The final 99% gate remains reserved for the paired score
   experiment.
5. The run demonstrates that missing predictions consume zero actions.
6. No terminal traceback, CUDA/OOM error, zero-action game, or artifact failure.
7. No competition submission is created.

Audit command:

```bash
python3 src/validate_arc3_predgate_dev_output.py \
  remote_outputs/candidate_duck_memory_predgate_dev_v1 \
  --minimum-coverage 0.90 \
  --output research/ARC3_PREDGATE_DEV_V1_AUDIT.json
```

## Kill / Stop Conditions

- prediction-gate installation fails;
- the model cannot produce a valid prediction before the first action;
- prediction format errors dominate and reduce a game to zero actions;
- the runtime reaches terminal error;
- any artifact is missing or malformed.

Do not tune parser vocabulary during this run. Treat failures as evidence and
repair them in a separate versioned candidate.

## Approval

Exact approval phrase:

`批准 ARC3 prediction-gate dev，不提交`
