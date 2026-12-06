# ARC-AGI-2 Selection Audit

Date: 2026-10-22 UTC

> **Policy status:** these TTT passes start from an existing pretrained
> checkpoint and are allowed under the current fine-tuning policy. Selection
> evidence does not by itself authorize an external run or submission.

## Scope

This audit uses the two public NVARC raw-candidate archives and the local
ARC-AGI-2 TTT archive. It makes no Kaggle requests, performs no training, and
does not create or submit a competition entry.

The implementation is [audit_nvarc_candidates.py](../src/audit_nvarc_candidates.py).
It reproduces the upstream seed scores before evaluating new policies.

## Public two-seed results

| Policy | Eval score | Paired delta vs seed 0 | 95% task-bootstrap CI | Lost outputs |
|---|---:|---:|---:|---:|
| Seed 0 `score_kgmon` | 28.47% | 0.00 | - | 0 |
| Seed 1 `score_kgmon` | 26.53% | -1.93 | - | - |
| Pooled-candidate `score_kgmon` | 29.44% | +0.97 | `[-1.94, +4.17]` | 2 |
| Per-run top-2 union | 29.03% | +0.56 | `[-2.22, +3.33]` | 2 |
| Confidence-gated pooled re-ranking | 30.56% | +2.08 | `[0.00, +5.00]` | 0 |
| Confidence-gated strongest-pass top-2 | 30.14% | +1.67 | `[0.00, +4.17]` | 0 |
| Rank-fusion gate on lowest-confidence 40% | 30.56% | +2.08 | `[0.00, +5.00]` | 0 |

The strongest-pass policy compares each pass's top-1 kgmon on outputs below
the median primary confidence, then keeps the selected pass's calibrated top
two intact. It gained `a6f40cea_0` and `b5ca7ac4_0` without losing any seed-0
output.

The pooled-gated policy scores slightly higher on the 120 public tasks, but it
is rejected because it failed the matching local replay described below.

The later rank-fusion policy resolves that operational conflict without using
raw scores across passes. For the lowest-confidence 40% of outputs it gives a
vote to each pass where a grid is top-1, then uses reciprocal within-pass rank
as the tie-break. It gains `36a08778_1`, `a6f40cea_0`, and `b5ca7ac4_0` with
no public output loss. Its five fixed task-fold deltas are
`[+0.83, 0, 0, +1.25, 0]` points, and its matching ten-output local replay
remains `5.0` task units.

## Quantile sensitivity and nested check

A finer replay from `q=0` through `q=1` shows a no-loss plateau at
`q=0.40-0.70`, all at `30.56%`. The original `q=0.40` is therefore not a
single-point threshold artifact.

The stronger test is task-disjoint nested selection: choose `q` on four folds,
then score only the held-out fold. That nested OOF score is `28.89%`, not
`30.56%`. Threshold choice is stable in four folds but selects `q=1` in the
remaining fold; the full-data headline therefore includes some selection
optimism. Keep the fixed-prior `q=0.40` policy for the pending complete local
A+B confirmation, but do not treat `+2.08` as an unbiased expected gain.
Artifacts:

- [`RANK_FUSION_SENSITIVITY.json`](RANK_FUSION_SENSITIVITY.json)
- [`audit_rank_fusion_sensitivity.py`](../src/audit_rank_fusion_sensitivity.py)

## Local matched replay

The untouched local first pass (A) produced five correct outputs. The
second-pass pool contained additional correct coverage, but naively pooling
all candidates amplified two wrong grids reproduced by both passes.

| Policy over the same local outputs | Task-weighted score |
|---|---:|
| Pass A only | 4.5 task units |
| Naive A+B pooled kgmon | 4.0 task units |
| Median-gated pooled re-ranking | 4.0 task units |
| Median-gated strongest-pass top-2 | 5.0 task units |
| Rank-fusion gate at q=0.4 | 5.0 task units |

The strongest-pass policy preserved the first pass's correct `a6f40cea_0`
candidate and added the second pass's correct `36a08778_1` candidate.

## Third-pass probe

`b5ca7ac4` is a hard case where pass A had no oracle and pass B generated the
truth but ranked it third. A new independent C pass moved the truth to rank 2,
and selecting the C pass's top two recovered it.

This proves that tail sampling has value, but it does not justify making a
third pass standard: when the earlier pass contains a more-confident but
reproducible wrong grid, comparing only top-1 can still select that pass.
The next improvement for this failure class needs an independent verifier, not
more evidence re-weighting.

## Rejected grid-feature reranker

A task-disjoint five-fold logistic reranker over answer-free grid properties
was tested as a possible verifier. Its best variant scored `29.72%`, below the
current rank-fusion selector's `30.56%`, and lost existing outputs. The
direction is rejected and is not imported by the candidate. The negative
result and feature list are retained in
[`GRID_RERANKER_AUDIT.md`](GRID_RERANKER_AUDIT.md).

## Decision

- Keep the rank-fusion selector with `q=0.4` in the local candidate.
- Do not import the grid-feature reranker.
- Keep the stronger primary answer unchanged on outputs above that quantile.
- Reject full-pool raw-score re-ranking and simple cross-seed agreement
  boosting.
- Treat the public `+2.08` estimate as promising but not statistically
  decisive because its bootstrap interval touches zero. Its local delta versus
  the previous strongest-pass policy is `+0.42` public points and zero on the
  matched ten-output replay.
- A further TTT pass may be evaluated only with a preregistered serial budget
  and an explicit expected-gain argument.
- No competition submission was made.

## Full local confirmation

Recorded at `2026-10-21T19:59:28Z`
(`2026-10-22T03:59:28+08:00`), a serial end-to-end run over all 120 public
evaluation tasks is in progress into
`kaggle_kernels/candidate_nvarc_adaptive/local_work/full_eval_passA/`.
Its submission will be produced with the rank-fusion selector. Incomplete
outputs are not treated as evidence until the run exits successfully.
