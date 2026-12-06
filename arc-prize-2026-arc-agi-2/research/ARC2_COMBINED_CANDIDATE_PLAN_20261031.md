# ARC2 combined candidate build plan

Recorded: `2026-10-31T20:28:00Z`

Status: `built_but_withdrawn_after_extra_view_replication_failure`

## Proposed candidate

Start from the exact `31.94` Woguoat control and change only:

1. set `LEVEL1_RHO=0` to enable the existing low-confidence extra-view path;
2. keep the original `output_confident` gate, so extra views do not run for
   confident outputs;
3. select `attempt_1` from the base pool with `.x` files excluded;
4. select `attempt_2` with the zero-parameter KGMon/augmentation-NLL top-two
   consensus over the full pool;
5. run the existing Astra expert after selection;
6. preserve attempt 1 and fail open to base selection on every optional layer.

No pixel guard, semantic framed-object expert, simple-program fallback, global
fine-tune, or task-ID dispatch is included.

## Built candidate

- directory:
  `kaggle_kernels/arc2_woguoat_triple_pass_gated_metric_astra`;
- 15 cells;
- notebook SHA-256:
  `cd1d2a68d900a19fa96b226759ec89b30a9b7d5ace930c790940d34ca0ecf429`;
- static validator passes;
- the existing four-task TTT outputs replay through the new finalizer:
  control `3/4`, composite `4/4`, attempt 1 unchanged;
- an actual gated-extra end-to-end smoke and second-seed replication remain
  pending.

## Why this set

Matched local components:

- metric consensus: `+2.083`, 3 gains, zero losses;
- extra-view matched panel: one gain, zero losses, one seed;
- Astra: `+0.833`, one gain, zero losses.

The CPU merge simulation reaches `27.361 -> 30.694`, five gains, zero losses.
This is an estimate, not an end-to-end result.

## Required gates before any dev request

1. independent second-seed extra-view replication passes;
2. exact control and treatment hashes are frozen;
3. only the scheduler gate, selector and Astra cells differ;
4. static validator and package tests pass;
5. a reduced real-TTT integration replay passes;
6. timeout accounting is explicit and the hidden-runtime budget remains
   plausible;
7. an end-to-end matched control/treatment question and approval scope are
   prepared.

The extra-view replication gate failed, so the built candidate is withdrawn.
No kernel push, retry, dev, dataset upload or scoring is authorized.
