# ARC3 Goal-Preference Dataset Audit

Created:

- UTC: `2026-10-24T21:08:00Z`
- UTC+8: `2026-10-25T05:08:00+08:00`

## Artifact

`datasets/arc3_goal_preference_v1/`

- `records.jsonl`: 5,996 records;
- `manifest.json`: split, counts, hashes, integrity;
- `README.md`: scope and limitations.

No model training has started.

## Composition

Game-disjoint split:

- train: 17 games;
- validation: 8 games (`bp35`, `cn04`, `lf52`, `lp85`, `ls20`,
  `sb26`, `sk48`, `su15`);
- split seed: `20261025`.

Record counts:

| Split | Source | Modality | Records |
|---|---|---|---:|
| train | optimal preference | control | 2,716 |
| train | optimal preference | click | 847 |
| train | Tufa no-op | control | 213 |
| train | Tufa no-op | click | 47 |
| validation | optimal preference | control | 1,135 |
| validation | optimal preference | click | 779 |
| validation | Tufa no-op | control | 237 |
| validation | Tufa no-op | click | 22 |

## Integrity

- duplicate `(game, level, action_index, kind)` keys: `0`;
- train/validation game overlap: `0`;
- invalid split labels: `0`;
- preference pairs with identical chosen/rejected action: `0`;
- malformed 64x64 board text: `0`.

## Claim boundary

- Positive actions come from verified optimal public routes.
- The rejected action in a preference is another legal or plausible action; it
  is not always counterfactually proven to be harmful.
- Tufa no-op records are real observed ineffective actions.
- This is training data, not a hidden-score validation set.
- The Tufa event subset has no separate redistribution license; keep it local.

## Next gate

The data gate is now materially improved, but training remains blocked on:

1. a deployable exact-target adapter or documented serveable surrogate;
2. target-model memory smoke testing on the 32 GiB local GPU;
3. tool-schema validation before any adapter run;
4. an early-kill budget for the first bounded epoch.

Until those are satisfied, inference-harness candidates remain the primary
score path.

## CPU ranker preflight

A small pairwise control ranker was tested on the fixed 17/8 game split using
visible board-color statistics, action identity, and recent-action relations:

- validation pairwise accuracy: `60.9%`;
- repeat-last-control heuristic: `70.6%`;
- no training process or checkpoint was started.

The learned simple ranker was rejected. This reinforces the earlier
game-disjoint click-ranker failure and argues against starting LoRA/SFT/RL
without a materially stronger representation or recovery-rich data.
