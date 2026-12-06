# H12: Prediction-Gated Action

Registered at `2026-10-23T18:22:55Z`.

## Hypothesis

Requiring every paid action to carry a code-graded visible prediction will
surface a wrong early goal or transition hypothesis sooner. If a step misses,
the gate stops the rest of the batch immediately and returns the mismatch as a
counterexample.

This is a single behavioral change relative to the solved-level-memory
candidate:

- control: same candidate notebook with `ARC3_PREDICTION_GATE=0`;
- treatment: `ARC3_PREDICTION_GATE=1`.

## Candidate Identity

- Candidate directory:
  `kaggle_kernels/candidate_duck_memory_predgate/`
- Candidate notebook SHA-256:
  `c8e3d077c589b3adf65c4f515055448b0ddaed20db99158290dc65534b4a1966`
- Gate module SHA-256:
  `463591183e7066bb67f8855a5f7be30a38f2d830af2e8c301dceb8f43444907d`
- Readiness:
  `research/ARC3_PREDGATE_CANDIDATE_READINESS.json`
- Plan:
  `research/experiments/plans/prediction_gate_memory_ab_4p.json`

## Runtime Contract

Every call must use:

```python
action(actions, predictions=[...])
```

There must be exactly one prediction string per action. Supported claims are:

- `noop`
- `change`
- `cell X,Y=V`, where V may be a model-visible color letter or hex digit
- `move X,Y DX,DY`
- `vanish X,Y`
- `region X0:X1,Y0:Y1`
- `level+1`
- `win`

All predictions are parsed before the first paid action. Missing or malformed
input therefore consumes zero actions. Batch steps execute one at a time; the
first mismatch stops the remaining batch.

## Local Evidence

The implementation is tested in the real sandbox subprocess, not only as a pure
parser:

- missing prediction: zero actions;
- malformed later prediction: zero actions;
- first mismatching step: action executes, remaining batch does not;
- matching batch: all steps execute and the result records the per-step grades.
- per-action grades are preserved in tool results and aggregate coverage/mismatch
  counters are atomically written to
  `/kaggle/working/prediction_gate_metrics.json`.
- pre-action rejections are counted separately and included in
  `overall_coverage`, preventing repeated missing predictions from leaving a
  100% executed-step coverage.
- notebook startup runs a four-case sandbox canary and fails closed before any
  model request if installation or mismatch truncation is broken.

The patch is also compiled and executed against the actual frozen
`dprime-base` sandbox, including its newer `stale_after` and guard hooks.

Cost context from the completed memory-only dev:

- `1246` environment actions across `1154` model requests (`1.08`
  actions/request), so stepwise host execution only modestly expands host
  calls;
- `917084` completion tokens for `1246` actions (`736` tokens/action);
- a 20-token prediction adds roughly `2.7%` completion tokens, leaving room
  inside the pre-registered `15%` ceiling.

These are cost estimates only. Compliance and score impact remain unmeasured.

## Pre-Registered Evaluation

- Panel: `stable_screen`;
- passes: `4`;
- paired seeds: `0,1,2,3`;
- same model, serving profile, game panel, token budget, and wall-clock budget
  for both arms.

Promotion gate:

- prediction coverage at least `99%`;
- at least `+1.0` mean RHAE or `+2` completed levels;
- no increase in zero-first-action, timeout, or missing-artifact runs;
- token/action increase no more than `15%` unless completion improves.

Kill rule:

- coverage below `99%`;
- no completion gain while token/action rises above `15%`;
- or reliability regressions described above.

## Current Status

Local implementation and static readiness are complete. No remote GPU dev has
been launched, no competition submission has been made, and no score uplift is
claimed.
