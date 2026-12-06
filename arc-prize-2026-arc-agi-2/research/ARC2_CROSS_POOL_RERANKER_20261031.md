# ARC2 cross-pool reranker audit

Recorded:

- UTC: `2026-10-31T08:13:00Z`
- UTC+8: `2026-10-31T16:13:00+08:00`

## Decision

`held_requires_independent_panel`.

A small logistic reranker over incumbent-pass ranks, independent NVARC seed
ranks, exact-grid support, and score margins produces a repeatable positive
task-disjoint OOF delta. It does not clear the full promotion gate:

- replacement precision is only about `5.7%`;
- the open model has up to two output losses in a fold partition;
- the independent transformed/held-out panel has not been run.

No dev request is justified. No Kaggle request, kernel push, dataset upload,
remote run, or submission was performed.

## Candidate universe

The model receives:

- incumbent Pass A and Pass B candidate rank;
- NVARC seed-0 and seed-1 candidate rank;
- exact-grid occurrence counts in each seed;
- score delta from each source's top candidate;
- top-1/top-2 vote counts, source coverage, reciprocal-rank sum;
- whether the candidate is incumbent `attempt_1` or `attempt_2`;
- shape equality and incumbent pass agreement.

It does not receive task IDs, evaluation labels at prediction time, or raw
truth grids as features.

There are `2,776` candidate rows over 172 outputs, including both incumbent
attempts. `72` rows are exact-correct.

## Repeated task-disjoint result

Each cell trains on four task folds and predicts the fifth, repeated over ten
independent salted fold partitions. Astra's promotion `0934a4d8_0` is frozen.

| C | Gate | Mean delta | Min delta | Max losses | Precision |
|---:|---|---:|---:|---:|---:|
| 0.01 | open | `+3.125` | `+2.500` | 2 | `5.6%` |
| 0.01 | any seed top-2 | **`+3.278`** | **`+2.778`** | **1** | `5.7%` |
| 0.01 | both seeds top-2 | `+1.250` | `+1.250` | 0 | `6.8%` |
| 0.03 | any seed top-2 | `+3.153` | `+2.778` | 1 | `5.4%` |
| 0.10 | any seed top-2 | `+2.944` | `+2.361` | 1 | `5.0%` |

The score is stable with respect to `C`: the any-seed-top-2 mechanism remains
positive across all tested regularizations. That is useful evidence that the
model is not relying on one exact coefficient fit.

The weak point is selectivity. Most replacements are not known-correct; the
model benefits partly because the retained `attempt_1` already solves many
outputs. That makes the public loss count insufficient to establish hidden
safety.

## Canonical OOF

The predeclared open `C=0.01` arm on one canonical task-disjoint split:

- score: `30.972` versus control `27.778`;
- delta: `+3.194`;
- 100 changed outputs;
- 6 correct novel replacements;
- 1 known loss (`36a08778_1`);
- task bootstrap 95% CI: `[+0.417, +6.667]`;
- probability delta positive: `0.985`.

The positive lower bound is encouraging, but the 100-output churn and `6%`
precision make it unsuitable as a finalist without independent confirmation.

## Why this is still held

The result is vulnerable to:

1. adaptation to the same 120 public evaluation tasks used to observe the
   cross-pool oracle;
2. dependence on the incumbent `attempt_1` already being correct;
3. a low replacement-precision regime that could lose a larger fraction on
   hidden tasks;
4. selecting the best C/gate after exploratory inspection.

Changing another probability threshold or top-k on this same panel would add
selection optimism rather than evidence.

## Required next evidence

The reranker family can advance only after one of:

- a transformed evaluation-task panel generated and scored locally with both
  candidate sources;
- a genuinely held-out candidate panel;
- an auxiliary verifier that raises replacement precision materially;
- an ensemble that preserves the OOF gain while reducing churn and losses.

Until then the status remains `held_requires_independent_panel`, with no dev
request.

## Evidence

- machine report: `research/ARC2_CROSS_POOL_RERANKER_20261031.json`;
- implementation: `src/audit_arc2_cross_pool_reranker.py`;
- tests: `tests/test_arc2_cross_pool_reranker.py`;
- experiment plan:
  `research/experiments/plans/arc2_cross_pool_reranker.json`;
- deterministic selector audit:
  `research/ARC2_CROSS_ARCHITECTURE_POOL_20261031.md`.
