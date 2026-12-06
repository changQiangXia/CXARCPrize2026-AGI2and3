# ARC2 verified Python-program agent pilot

Recorded:

- UTC: `2026-11-01T20:26:18Z`
- UTC+8: `2026-11-02T04:26:18+08:00`

Status: `kill_local_7b_agent`

## Mechanism

The local `Qwen/Qwen2.5-Coder-7B-Instruct` model was asked to write a complete
Python `transform(grid)` program from the visible demonstrations and test
inputs.  Generated programs ran in a timeout-bounded subprocess.  A program
was admitted only if it reproduced every demonstration exactly; test outputs
were aggregated only with independent verified-program agreement.

The source idea comes from the public ARC agent branch:

`madarshbb/arc-agent-sub-q38-direct-b98k-c16-792ef9`

Its direct mode has an observed `15.69` public score, while the newer
program-agent title has no public score.  It is useful as an architecture
idea, not as verified score evidence.

## Results

### Digits grid format

Four fixed tasks, four samples each:

```text
8f3a5a89  31f7f899  332f06d7  800d221b
```

- programs extracted: `16/16`;
- programs reproducing all demonstrations: `0`;
- verified outputs: `0`;
- exact candidates: `0`;
- wall time: `34.5s`.

### JSON grid format

`8f3a5a89` with a larger prompt budget and 16 samples:

- programs extracted: `16/16`;
- programs reproducing all demonstrations: `0`;
- programs reproducing even one demonstration: `0/16`;
- verified outputs: `0`.

The same failure also occurred with the original digit-row prompt and 16
samples.  The model generated syntactically plausible but semantically
unrelated transformations such as unconditional recolouring or a fixed
subtract-and-shift operation.

## Decision

Kill the 7B code-agent branch for ARC2 candidate generation.  Do not upload
the model, do not build a Kaggle candidate, and do not spend a dev slot.

A stronger instruction/code model could be reconsidered only with:

- at least one verified programme on this fixed panel;
- two independently agreeing verified programmes for deployment;
- a full demonstration-only audit on a larger task-disjoint panel;
- a runtime that fits the 240-task hidden run.

Artifacts:

- `research/ARC2_CODE_AGENT_PILOT_20261102.json`;
- `research/ARC2_CODE_AGENT_8F_SAMPLES16_20261102.json`;
- `research/ARC2_CODE_AGENT_8F_JSON16_20261102.json`;
- `src/arc2_code_program_agent.py`;
- `src/run_arc2_code_agent_panel.py`.
