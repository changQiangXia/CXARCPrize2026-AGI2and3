# ARC2 K2 frozen learner transfer plan

Recorded:

- UTC: `2026-10-31T23:29:00Z`
- UTC+8: `2026-11-01T07:29:00+08:00`

Status: `base_evaluation_running`

## Source

Public Kaggle kernel:

`tomdupuis24/arc-agi-2-frozen-learner`

Public dataset:

`tomdupuis24/k2-learner`

The dataset is CC BY 4.0 and contains a 25.5 MB checkpoint plus source.

- model: static in-context transformer;
- parameters: `6,375,523`;
- canvas: `30 x 30`;
- patch: `3`;
- width: `256`;
- layers: `8`;
- heads: `8`;
- checkpoint SHA-256:
  `03b3344ff6c1f54b0d2df9932789ead4824b6e89a6f307d02d77e1276fb33330`;
- inference: 8 dihedral views x 4 colour permutations = 32 views;
- no test-time weight updates.

The author's training metadata reports `0/81` exact on unseen generated
families and explicitly says to expect about zero on ARC-AGI-2. This model is
therefore not treated as a replacement solver.

## Why it is still worth testing

The model is a genuinely different architecture from Qwen and TRM, costs only
25 MB, and its cell-level dev accuracy is about `0.78-0.80` despite poor exact
accuracy. It may still provide an independent soft prior for ranking existing
Qwen candidates even when it cannot produce an exact grid itself.

## Ordered tests

1. Run the unchanged 32-view model on all 120 public-evaluation tasks.
2. Measure exact top-two score, safe duplicate/placeholder fill, and whether
   any exact truth lies outside the Qwen candidate pool.
3. If exact contribution is zero, compare candidate distance to K2 predictions
   on the 16 known Qwen selection misses.
4. Pre-register one low-capacity reranking rule only if the truth appears
   materially closer to K2 than the incumbent candidate.
5. A fine-tuning pilot is allowed only if the zero-training signal is not
   completely inert.

Any fine-tune must:

- start from the published checkpoint;
- exclude all public-evaluation and provided-test task IDs;
- hold out a deterministic task-disjoint ARC-training validation split;
- use one GPU process and save fixed checkpoints;
- first run a short step-budget pilot rather than assuming the model can
  transfer at useful strength.

## Evidence

- runner: `src/audit_arc2_frozen_learner.py`
- fine-tune scaffold: `src/finetune_arc2_k2_learner.py`
- local source:
  `research/public_refresh_20261101/frozen_learner_data/`

No remote run, kernel push, dataset upload, dev submission or scoring action
has been performed.
