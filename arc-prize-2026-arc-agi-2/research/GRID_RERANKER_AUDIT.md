# ARC-AGI-2 Grid-Feature Reranker Audit

Recorded:

- UTC: `2026-10-21T20:02:35Z`
- UTC+8: `2026-10-22T04:02:35+08:00`

## Hypothesis

The two seed archives already contain many correct answers outside top-2. A
small answer-free grid prior might recover some of that oracle coverage without
another TTT pass.

The audited features include output shape relative to the test input and train
outputs, palette overlap, background ratio, symmetry, row/column diversity,
adjacency changes, candidate rank, cross-run coverage, and within-run score
delta. Labels are used only inside task-disjoint five-fold training.

## Result

The current rank-fusion selector scores `30.56%` on the same 120-task panel.

| Model regularization | OOF score | Delta vs current | Outputs gained | Outputs lost |
|---|---:|---:|---:|---:|
| C=0.01 | 29.72% | -0.83 | 0 | 1 |
| C=0.03 | 29.72% | -0.83 | 0 | 1 |
| C=0.10 | 29.72% | -0.83 | 1 | 2 |
| C=0.30 | 29.72% | -0.83 | 1 | 2 |
| C=1.00 | 29.72% | -0.83 | 1 | 2 |

The model was also evaluated unconditionally and restricted to the
lowest-confidence 40% of outputs. Neither variant improved the current policy.

## Hard-constraint follow-up

Low-degree-of-freedom filters were tested after the learned model failed:
train-output shape membership, test-input shape equality, known palette,
palette overlap, and low adjacency disagreement.

On the lowest-confidence 40% of outputs, none changed the `30.56%` score or
lost/added an output. Applying the filters to every output was neutral or
harmful; the largest regressions were:

- known palette only: `27.92%`, five output losses;
- train-output shape only: `29.31%`, two losses;
- palette overlap >= 0.8: `29.72%`, one loss.

No hard constraint is promoted.

## Decision

Reject the learned grid-feature reranker and the tested hard-constraint
variants for the current candidate. Generic shape, palette, and symmetry
features do not carry enough stable signal across task folds; regularizing
harder only collapses toward the same losses.

The implementation remains as
[`audit_grid_reranker.py`](../src/audit_grid_reranker.py) for reproducibility
and future feature additions. It is not imported by the candidate notebook.
