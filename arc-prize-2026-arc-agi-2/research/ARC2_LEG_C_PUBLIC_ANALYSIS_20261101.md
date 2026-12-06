# ARC2 public Leg C induction analysis

Recorded:

- UTC: `2026-11-01T06:27:00Z`
- UTC+8: `2026-11-01T14:27:00+08:00`

Status: `source_audited_sandbox_passed_local_4b_smoke_pending`

## What the public kernel does

`koushikrudra/failed-in-aimo` contains a pre-pass named **Leg C**:

1. prompt a code model for a Python `transform(grid)` using a bounded
   35-primitive ARC DSL;
2. execute candidates in a torch-free subprocess with AST restrictions,
   SIGALRM timeouts and a single-namespace exec;
3. retain only programs that reproduce every demonstration pair;
4. vote verified test outputs and place them ahead of the base attempt.

This is a genuinely different candidate-generation route from TTT and
reranking. It can generate a grid that is absent from the neural candidate
pool.

## Evidence boundary

The public kernel metadata does **not** list a
`Qwen2.5-Coder-7B-Instruct` model source. The script explicitly fails open when
that model is absent:

- no model found -> empty results -> base pipeline unchanged.

Therefore the public notebook title alone cannot establish that Leg C
contributed to its score. The mechanism remains a hypothesis until a local
model run produces train-verified outputs.

## Local sandbox validation

The extracted public implementation (`arc_induction_v2.py`) passed all nine
sandbox self-tests with no model:

- DSL reachability;
- import/while/dunder rejection;
- missing-transform rejection;
- runaway-loop timeout;
- failed-logic partial result;
- verified test prediction;
- cheat-sheet/runtime consistency.

Source SHA-256:
`9618f81bc3df02fe837bc913fde3d77a4824f861d652d6c0a0b0e4ff1817f73f`.

## Local experiment

The available local `qwen3_4b_grids15_sft139` checkpoint will be used only as
a small-budget smoke substitute, with one GPU worker and attempt-2-only merge:

- panel: fixed 24-task D4 confirmation panel;
- budget: 0.25 GPU-hour;
- `k1=2`, `k2=1`;
- no model download and no online action;
- no output if the model fails or no program verifies.

Plan:
`research/experiments/plans/arc2_legc_4b_smoke.json`.

The 4B model is not a coder checkpoint, so a negative smoke is only weak
evidence against the available substitute, not against the public 7B path.

The local 4B smoke was attempted. Its supplied tokenizer is a grid-only
WordLevel tokenizer without `[UNK]`/chat metadata; after a ChatML fallback it
failed at tokenization before generating any program. All four tasks ended
with `0` verified outputs. This is a model/tokenizer incompatibility, not
evidence against the public Qwen2.5-Coder-7B path.

## Merge safety

The public merge can preempt `attempt_1` with a verified induction output.
For our risk profile, the local experiment will only fill `attempt_2` and will
leave `attempt_1` byte-frozen. This prevents a false-positive program from
destroying an already-correct first attempt.

No Kaggle push, dev run, dataset upload, or scoring submission is authorized.
