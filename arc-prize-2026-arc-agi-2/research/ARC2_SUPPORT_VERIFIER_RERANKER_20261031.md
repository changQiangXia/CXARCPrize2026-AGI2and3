# ARC2 support-verifier reranker

Recorded:

- UTC: `2026-10-31T10:10:00Z`
- UTC+8: `2026-10-31T18:10:00+08:00`
- Status: `rejected_public_oof`

## Question

Can a low-capacity task-disjoint verifier select exact lower-rank repairs more
reliably than the frozen top-two three-of-four pixel supermajority?

The attempt-1-wrong audit shows:

- 11 outputs have both incumbent attempts wrong while an exact A/B top-four
  candidate exists;
- the frozen top-two rule recovers 3;
- 8 net-new outputs still require lower-rank candidate selection or synthesis.

Simply changing top-k or vote thresholds would reuse the same inspected panel
and is not accepted.

## Candidate universe

The verifier receives answer-free candidates from:

- Pass A and Pass B KGMon top-six exact grids;
- unweighted top-two pixel majority;
- weighted top-four pixel consensus;
- top-two three-of-four pixel supermajority;
- top-four five-of-eight pixel supermajority;
- incumbent `attempt_2` as an explicit abstention fallback.

`attempt_1` remains fixed. Incumbent `attempt_2` is replaced only when the
verifier assigns a candidate enough probability to cross the frozen threshold.

## Features

The 28 answer-free features cover:

- source exact ranks, reciprocal ranks, and score margins;
- exact source coverage;
- top-two pixel support;
- changed-pixel ratio and distance from `attempt_1`;
- connected components and largest-component fraction of the change mask;
- colour-histogram distance;
- board area;
- synthesis-rule identity;
- incumbent identity flags.

No task ID, truth pixels, truth rank, score label, or validation label is used
as an input feature.

## Validation

The model is a shallow `HistGradientBoostingClassifier` with bounded depth,
balanced class weights, and fixed hyperparameters.

Validation uses ten independent salted task-disjoint five-fold partitions.
Training rows come only from outputs whose `attempt_1` is wrong. The frozen
probability threshold is `0.5`.

Candidate-set static smoke:

- candidate outputs: 129;
- candidate rows: 989;
- positive exact-candidate rows: 22;
- feature count: 28.

The strongest univariate smoke-test AUCs are:

| Feature | AUC |
|---|---:|
| reciprocal Pass-B rank | 0.719 |
| fraction of pixels with at least two top-two votes | 0.710 |
| Pass-B score delta | 0.693 |
| unweighted top-two majority rule flag | 0.675 |
| top-two three-of-four rule flag | 0.672 |
| exact source coverage | 0.654 |

These are input-only diagnostics, not model results or promotion evidence.

No model fit started while the GPU runner was active. The full serial fit
began only after the targeted runner and watcher exited and the GPU was idle.

## Gate

The selector can advance only if:

- mean delta is at least `+2.5`;
- every task partition is positive;
- at least three net-new outputs are retained;
- known output losses in the weak tail are zero;
- replacement precision is at least 10%;
- the task bootstrap lower bound is non-negative.

Passing public OOF still only sends the frozen selector to the separate
screen-confirm stress panel. It does not authorize dev.

## Result

The pre-registered ten-partition run completed without changing the model,
features, threshold, or candidate universe:

| Metric | Result |
|---|---:|
| Mean delta | **`+0.861`** |
| Minimum partition delta | `+0.833` |
| Maximum partition delta | `+1.111` |
| Output losses | `0` |
| Mean replacement precision | `21.0%` |
| Minimum net-new outputs | `1` |
| Bootstrap lower bounds | non-negative |

The selector consistently recovered `b5ca7ac4_0` and recovered
`b6f77b65_0` in one of ten partitions. It remained far below the required
`+2.5` effect and the minimum three net-new outputs.

Decision: `rejected_public_oof`. Do not lower the probability threshold,
increase top-k, or retrain on the same public panel to rescue this result.

## Artifacts

- plan:
  `research/experiments/plans/arc2_support_verifier_reranker.json`
- implementation:
  `src/audit_arc2_support_verifier.py`
- tests:
  `tests/test_audit_arc2_support_verifier.py`
