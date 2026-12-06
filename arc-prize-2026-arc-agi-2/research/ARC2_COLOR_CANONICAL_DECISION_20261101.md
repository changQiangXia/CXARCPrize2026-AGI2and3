# ARC2 task-wide color canonicalization decision

Recorded:

- UTC: `2026-10-31T23:38:00Z`
- UTC+8: `2026-11-01T07:38:00+08:00`

Status: `reject_canonical_duplicate_filler`

## Mechanism

The treatment applies one deterministic permutation of all ten colours to every
grid in a task. Colours are ordered by aggregate frequency across
demonstrations, demonstration outputs and test inputs, with numeric colour as
the tie-break. The exact inverse map is applied to every generated output.

This follows the best available historical ARC representation evidence:
the ARC Prize 2024 21st-place report describes a frequency-ranked colour remap
as an approximately `+2%` integration improvement.

## Panel

The fixed panel contains every public output where the incumbent produced two
identical wrong attempts:

```text
4e34c42c  5961cc34  abc82100  f560132c
```

- tasks: 4;
- outputs: 7;
- all four tasks changed colour order;
- one serial GPU process;
- same Qwen checkpoint, LoRA rank, TTT budget, DFS and decoder as the local
  Koushik lineage;
- no extra views were added inside the model.

## Result

- generated candidate files: `39`;
- unique candidates across the seven outputs: `21`;
- outputs with any candidate: `2/7`;
- exact outputs in the complete canonical candidate pool: `0`;
- safe duplicate-slot activations: `2`;
- exact gain: `0`;
- exact loss: `0`.

The two outputs with candidates, `4e34c42c_1` and `5961cc34_0`, both had a
truth shape but wrong content. The task-wide view did not recover any truth
outside the incumbent pool.

## Execution note

The GPU work completed, but the first post-processing pass hit a NumPy/list
type bug in candidate inversion. The runner was fixed and all 39 candidates
were post-processed from disk without repeating model inference. A second
issue, treating a fallback grid as a generated candidate for an uncovered
output, was also fixed before the final report.

## Decision

Reject the task-wide colour canonical view for this cycle. Do not build or
push a dev candidate from it.

The mechanism remains a valid representation hypothesis, but this fixed panel
produced no candidate coverage and no exact output.

## Evidence

- implementation: `src/arc2_color_canonicalization.py`
- runner: `src/run_arc2_color_canonical_panel.py`
- tests: `tests/test_arc2_color_canonicalization.py`,
  `tests/test_run_arc2_color_canonical_panel.py`
- report: `research/ARC2_COLOR_CANONICAL_SCREEN_20261101.json`
- candidates:
  `research/arc2_color_canonical_duplicate_screen_20261101/run/`
