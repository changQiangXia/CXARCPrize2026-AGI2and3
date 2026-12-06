# H23: Full-Board Route-Click Heatmap

Recorded:

- UTC: `2026-10-25T06:10:00Z`
- UTC+8: `2026-10-25T14:10:00+08:00`

## Purpose

The honest component-center candidate set covered only 32 of 200 route-click
states. This exploratory screen asked whether a dense 64x64 saliency model
could recover arbitrary click coordinates instead.

This experiment was exploratory rather than preregistered. It is retained as
negative evidence and was not promoted or embedded.

## Setup

- 182 official-public route-click states across 15 games;
- 19 input channels: 16 color planes, normalized row/column, and border mask;
- four dilated convolution blocks with a 31-pixel receptive field;
- 64x64 softmax target, interior cells only;
- 3.4M-parameter model trained on the local 32 GiB vGPU;
- five game-grouped folds, 55 epochs per fold, one seed;
- no parametric_25 or Skyfall data.

## Result

| Metric | Result |
|---|---:|
| exact route-click top-1 | `0.0000` |
| within Manhattan distance 2 | `0.0165` |
| exact repeat-last-click baseline | `0.2912` |

Every held-out fold collapsed to a non-target saliency mode. Exact-pixel click
prediction is not learnable from 182 states with this dense multiclass setup,
and the dense model is substantially worse than repeat-last-click.

## Decision

Reject the full-board heatmap. Keep the compact component-center click scorer
as a goal-agnostic advisory tool only. Do not spend a confirmation run or add a
larger image model without substantially more exact click labels and a
different candidate-generation formulation.
