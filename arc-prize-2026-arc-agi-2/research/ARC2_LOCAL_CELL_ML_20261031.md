# ARC2 local cell-level ML audit

Recorded: `2026-10-31T15:17:00Z`

Decision: `reject_local_cell_ml`

## Hypothesis

A task-local traditional ML model may learn same-shape transformations from
demonstrations without neural generation. Inputs were local colour windows plus
row/column and border-position features; labels were output cell colours.

The model is accepted only if it reproduces every demonstration exactly.

## Models

- ExtraTrees / RandomForest;
- neighbourhood radius 1 and 2;
- 40 trees per task;
- no task ID, global checkpoint, or evaluation-label feature.

## Results

| Model | Radius | Train-exact tasks | Held-out exact tasks |
|---|---:|---:|---:|
| ExtraTrees | 1 | 56 | 0 |
| RandomForest | 1 | 40 | 0 |
| ExtraTrees | 2 | 67 | 0 |
| RandomForest | 2 | 49 | 0 |

The models can fit in-sample demonstrations but none reproduced even one full
test output across the 120 evaluation tasks. Local colour lookups therefore
memorize patches without learning the required object or global relation.

## Candidate-repair follow-up

The cell model was also used only to repair existing Qwen candidates:

- confidence thresholds `0.80`, `0.90`, `0.95`, `0.98`, `1.00`;
- at most `1`, `2`, `4`, `8`, or `16` changed pixels.

No setting produced an exact gain. Even the safest configurations lost
`b6f77b65_2`; broader settings lost additional outputs. The best result was
the unchanged control, never the ML repair.

## Decision

Reject this cell-level ML family. Do not integrate it and do not request dev.
Further work should model objects, lines, grids, or cross-object relations
rather than independent pixels.
