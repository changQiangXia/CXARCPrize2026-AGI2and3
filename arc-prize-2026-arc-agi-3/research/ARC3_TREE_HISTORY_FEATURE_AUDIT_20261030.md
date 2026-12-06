# ARC3 tree history-feature audit

Recorded:

- UTC: `2026-10-30T13:35:09Z`
- UTC+8: `2026-10-30T21:35:09+08:00`

## Purpose

The dense Skyfall failure analysis found five top-two misses in
`key-strip-rover`, all involving a sustained `DOWN` movement pattern. This
audit tests whether short-window action-history features can repair that class
without changing the production candidate.

Training used only official-public counterfactual datasets. Skyfall generated
games remained evaluation-only.

## Full feature model

The first model added eight history features to the v4 feature vector:

- trailing action run length;
- candidate continuation of the run;
- candidate continuation after at least three identical actions;
- recent switch rate;
- recent reverse-pair rate;
- last-three candidate fraction;
- candidate match with the penultimate action;
- last-three-same indicator.

It was trained with the same game-disjoint folds and evaluated against v4 on
the same 331 official-public states.

| Metric | v4 | history | delta |
|---|---:|---:|---:|
| OOF top-one | 92.15% | 91.84% | -0.30 pp |
| OOF top-two | 97.89% | 97.58% | -0.30 pp |
| no-op top-one | 91.04% | 90.30% | -0.75 pp |
| no-op top-two | 100.00% | 100.00% | 0 |
| dense Skyfall top-one | 95.83% | 96.76% | +0.93 pp |
| dense Skyfall top-two | 97.69% | 97.22% | -0.46 pp |

The model was rejected. It lost one `cd82` top-two state and had no stable
official-public gain.

## Restricted ablations

Three restricted variants were run:

| Variant | OOF top-one | OOF top-two | Dense top-two | Decision |
|---|---:|---:|---:|---|
| run-only, depth 8 | 93.05% | 96.98% | 97.22% | reject: 3 top-two losses |
| switch+run, depth 8 | 92.45% | 97.28% | 97.22% | reject: 2 top-two losses |
| full, depth 6 / leaf 5 | 92.75% | 97.58% | 97.69% | reject: 1 `cd82` top-two loss |

The run-only model had the largest single-seed top-one gain (`+0.91 pp`) but
lost top-two hits in `cd82` and `g50t`. A top-one gain is not sufficient for
the deployed advisor, whose primary safety property is top-two candidate
recall.

## Candidate-set-preserving reorder

A safer treatment kept the v4 top-two set byte-for-byte and used the history
model only to reorder the two displayed actions when its top-one belonged to
that set.

Five fixed seeds were tested. The reorder therefore could not change top-two
recall by construction.

| Variant | Mean OOF top-one delta | Mean no-op top-one delta | Mean dense top-one delta | Positive no-op folds | Decision |
|---|---:|---:|---:|---:|---|
| run-only | +0.48 pp | +0.60 pp | 0.00 pp | 1 | reject below MDE |
| full, regularized | +0.66 pp | +1.34 pp | +0.93 pp | 1 | reject fold-stability |

The full regularized arm reached the top-one MDE and preserved top-two recall,
but its gain was concentrated in one no-op-bearing fold (`m0r0`) and was not
stable enough under the registered rule. The apparent `wa30` gain was not a
stable no-op-fold gain.

## Decision

- reject all history-feature variants and safe reorders;
- keep `arc3_tree_direction_advisor` and its v4 model frozen;
- do not change the prompt, margin, safe ranking, or kernel;
- record action-history continuation as a useful failed hypothesis rather than
  adding a broad feature set to the final candidate.

## Artifacts

- `research/experiments/plans/arc3_tree_history_features_h91.json`
- `research/experiments/plans/arc3_tree_history_ablations_h92.json`
- `research/experiments/plans/arc3_tree_history_safe_reorder_h93.json`
- `research/ARC3_TREE_HISTORY_FEATURE_CV_20261030.json`
- `research/ARC3_TREE_HISTORY_RUN_ONLY_CV_20261030.json`
- `research/ARC3_TREE_HISTORY_SWITCH_RUN_CV_20261030.json`
- `research/ARC3_TREE_HISTORY_FULL_REGULARIZED_CV_20261030.json`
- `research/ARC3_TREE_HISTORY_SAFE_REORDER_AUDIT_20261030.json`

No Kaggle push, dev run, or scoring submission was performed.
