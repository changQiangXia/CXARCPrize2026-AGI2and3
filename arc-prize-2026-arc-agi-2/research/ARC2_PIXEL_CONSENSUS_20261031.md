# ARC2 pixel-consensus repair audit

Recorded:

- UTC: `2026-10-31T08:30:26Z`
- UTC+8: `2026-10-31T16:30:26+08:00`

## Decision

`held_requires_independent_panel`.

Pixelwise majority across the top-two KGMon candidates from each independent
NVARC seed produces a public gain of `+3.333` points with no known output loss.
The bootstrap lower bound is positive. It is still not eligible for dev because:

- 61 output attempts are changed;
- only 5 of those changes create a new correct output;
- the rule has not yet passed the transformed independent panel;
- public truth was used to observe this mechanism before the audit.

## Rule

For each output:

1. keep `attempt_1` unchanged;
2. take the top two unique KGMon candidates from seed 0;
3. take the top two unique KGMon candidates from seed 1;
4. ignore candidates whose shape differs from incumbent `attempt_2`;
5. compute an unweighted pixelwise majority;
6. break ties in favor of the incumbent pixel;
7. replace `attempt_2` only if the consensus grid differs.

Known Astra promotions are protected. No model, GPU, Kaggle API, kernel, or
submission is used by this CPU-only audit.

## Public result

| Metric | Result |
|---|---:|
| Control | `27.778` |
| Pixel consensus | **`31.111`** |
| Delta | **`+3.333`** |
| Changed outputs | 61 |
| Gained outputs | 5 |
| Lost outputs | 0 |
| Correct replacements | 5 |
| Replacement precision | `8.2%` |
| Bootstrap 95% CI | `[+0.833, +6.667]` |
| Probability of positive delta | `0.994` |

Gains:

- `7ed72f31_0`;
- `800d221b_0`;
- `80a900e0_0`;
- `8e5c0c38_0`;
- `8f3a5a89_0`.

Important safety fact:

- 4 changed outputs had a correct incumbent `attempt_1`; changing their
  `attempt_2` could not reduce the score;
- 0 changed outputs had a correct incumbent `attempt_2`;
- therefore the public zero-loss result is not merely a coincidence of
  replacing an already-correct second attempt.

This is stronger behavioral evidence than the earlier generic logistic
selector, but it does not prove hidden safety.

## Task-disjoint stability

The gain is distributed over three of the five fixed task folds:

| Fold | Delta | Tasks gained | Tasks lost |
|---:|---:|---:|---:|
| 0 | `+4.839` | 2 | 0 |
| 1 | `0.000` | 0 | 0 |
| 2 | `+5.357` | 2 | 0 |
| 3 | `+3.448` | 1 | 0 |
| 4 | `0.000` | 0 | 0 |

This is not a single-task outlier, but two folds contain no evidence either
way. The five-gain result is still a small sample.

## Sensitivity

The canonical rule is not a lone threshold artifact:

- top-2 consensus with or without attempt 2 as a pixel prior: `+3.333`, no loss;
- equally weighted and reciprocal-rank weighting: `+3.333`, no loss;
- top-1 without the incumbent prior: `+1.250`, no loss;
- top-3 without prior: `+2.500`, but 3 losses;
- top-3 with rank weighting: `+3.194`, 1 loss.

The pre-registered top-2/no-prior/unweighted arm remains the primary rule. Later
variants are sensitivity checks, not permission to choose the best cell after
seeing truth.

## Interpretation

Supported:

1. Complementary candidate errors can be averaged into correct grids that are
   not necessarily the top-ranked output from either seed.
2. The public result is no-loss under the canonical top-2 rule.
3. The gain appears in three fixed task folds.
4. The rule is deterministic, cheap, and answer-free at inference.

Not supported:

1. Hidden-test safety.
2. A production-ready candidate.
3. That the `+3.333` public delta is unbiased.
4. That changing 61 attempts is justified without independent confirmation.

## Next gate

The transformed two-seed panel is currently running locally. The mechanism is
eligible for a larger independent panel only if:

- it does not lose an output against either seed control;
- it gains at least one output on the four-output transformed panel.

A failure kills the pixel-consensus direction. A pass justifies a larger panel,
not a dev request.

## Evidence

- machine report: `research/ARC2_PIXEL_CONSENSUS_20261031.json`;
- implementation: `src/audit_arc2_pixel_consensus.py`;
- tests: `tests/test_arc2_pixel_consensus.py`;
- transformed panel plan:
  `research/experiments/plans/arc2_transformed_support_panel.json`;
- transformed panel runner:
  `src/run_arc2_transformed_support_panel.py`.
