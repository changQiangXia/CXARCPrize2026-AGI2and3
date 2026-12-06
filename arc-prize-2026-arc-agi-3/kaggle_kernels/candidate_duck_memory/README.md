# ARC3 Franzen Memory Candidate

This private candidate is the exact `dfranzen` Milestone 2 v1 base plus one
score mechanism: cache-safe solved-level memory.

## Frozen source

- Base kernel: `dfranzen/arc-agi-3-milestone-2-solution`
- Base version: `1`
- Base public observation: `34.30`
- Base notebook SHA-256:
  `0c1680f6ea68fd4fa8ec6d92f6588be82a58f58cc1e0e94cb612aead74af5e6c`
- Memory reference: `lalalia9/arc3-franzen-v19` v1
- Memory reference public observation: `31.46`

The candidate intentionally excludes the D-prime priority replacement,
stagnation guards, level-1 priority floor, lexical/object view, and additional
prompt layers.

The base launcher includes the infrastructure-only hardening proven in the
successful v9 run: unusable `libcuda` stubs are replaced with the host driver,
system `sitecustomize` is isolated from the serving venv, and host NVIDIA
library paths are included in the runtime environment.

## Mechanism

When a level is cleared, the runtime records:

- the level number and action count;
- the winning attempt's last 30 actions;
- the tail of the winning reasoning;
- a compact `Rule for level N:` line requested from the model.

The records are rendered into one bounded block at the end of the system prompt.
The block is only rewritten when the rolling history is actually drained, so the
shared system-prefix cache is not invalidated on every turn.

## Controls

- Candidate: `ARC3_SOLVED_LEVEL_MEMORY=1`
- Exact-base control: `ARC3_SOLVED_LEVEL_MEMORY=0`
- Integration failure default: fail open to the base (`ARC3_SLM_STRICT=0`)

Runtime status is written to:

`/kaggle/working/solved_level_memory_status.json`

## Evidence

- Static validation:
  `research/ARC3_MEMORY_CANDIDATE_READINESS.json`
- Memory audit:
  `research/ARC3_SOLVED_MEMORY_AUDIT.md`
- Pre-registered experiment:
  `research/experiments/solved_memory_ledger.json`
- Dev request:
  `research/DEV_REQUEST_MEMORY.md`

## Status

Static and unit validation pass. No Kaggle dev run or competition submission
has been made. A remote dev run requires explicit user approval.
