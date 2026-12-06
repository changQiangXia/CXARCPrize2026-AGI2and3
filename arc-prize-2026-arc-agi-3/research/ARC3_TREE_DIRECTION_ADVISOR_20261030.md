# ARC3 tree direction advisor

Recorded: `2026-10-30T11:09Z` / `2026-10-30T19:09+08:00`

## Decision

The 3.3 GB Qwen advisor is replaced as the primary candidate by a 3.05 MB pure
NumPy ExtraTrees ranker. The tree model is faster, has no model-load failure
surface, uses no GPU, and is substantially stronger on the actual no-op trigger
domain.

## Training data

Two official-public datasets were combined:

1. `arc3_counterfactual_direction_v1`:
   - 197 route-prefix states;
   - 13 games;
   - one to three immediately effective actions per state.
2. `arc3_public_noop_direction_v1`:
   - exact states immediately following an observed no-op;
   - 519 no-op states inspected;
   - 134 eligible states from 6 games;
   - five equal control probes per restored state;
   - zero replay errors.

All boards use the production Duck color alphabet
`WwgGcBMPRbSYOrNp`.

## Game-disjoint results

| Cohort | States | Top-1 | Top-2 recall | Random top-1 |
|---|---:|---:|---:|---:|
| Combined OOF | 331 | 92.15% | 97.89% | 62.15% |
| Route-prefix subset | 197 | 92.89% | 96.45% | 57.46% |
| Public no-op subset | 134 | 91.04% | 100.00% | 69.03% |

For the no-op subset with tree margin `>=0.20`:

- coverage: about 90%;
- top-1: 99.17%;
- top-2: 100%.

Combined OOF with deployment margin `>=0.10`:

- 299 / 331 states retained;
- top-1: 94.98%;
- top-2: 99.00%.

At margin `>=0.20`, 262 states remain with `97.71%` top-1 and `98.85%`
top-2. The final activation gate was subsequently lowered to `0.04` after real
dev-event replay showed that `0.10` was nearly inert.

## Independent OOD result

The model was not trained on Skyfall generated games.

Skyfall one-step holdout:

- 234 checkpoints inspected;
- 23 eligible states from 4 games;
- zero probe errors;
- top-1: 91.30%;
- top-2: 95.65%;
- random top-1: 56.30%;
- game W/T/L versus random: 4/0/0.

## Runtime design

- pure NumPy JSON tree inference;
- CPU time per trigger is approximately milliseconds;
- top-two action text hint;
- top-1 minus top-2 probability margin `>=0.04`;
- no-op/game-over evidence veto;
- at most 6 calls per game and 2 per level;
- 12-second cooldown;
- fail-open on missing/invalid model;
- never executes an action.

## Activation-gate revision

Replayed event logs:

- ten existing H87 dev games;
- 1,785 recorded environment actions;
- 338 analysis-batch prompt boundaries;
- 11 trigger opportunities at those boundaries after reconstructing no-op,
  summary, and visible-repeat state.

The replay omits wall-clock cooldown because the event files do not carry
timestamps. Under the candidate's 6/game and 2/level caps:

| Margin | Accepted injections | Games reached |
|---:|---:|---:|
| `0.10` | 4 | 4 |
| `0.08` | 6 | 4 |
| `0.06` | 7 | 4 |
| `0.04` | 7 | 4 |
| `0.02` | 9 | 5 |

Machine-readable replay:
`ARC3_TREE_DIRECTION_BATCH_REPLAY_20261030.json`.

At `0.04`:

- no-op OOF retains `130/134` states with `100%` top-2 recall;
- Skyfall holdout retains `23/23` states with `100%` top-2 recall;
- top-1 on the retained no-op OOF states is `92.31%`, versus `91.04%` on the
  full subset.

The production gate was therefore changed from `0.10` to `0.04`. This changes
activation frequency, not model weights. A per-environment-action replay
overcounts prompt opportunities and is retained only as an upper-bound
sensitivity check. The production H87 run reported 498 advisor calls because
the harness can rebuild the same prompt more than once; caches can turn some
of those repeats into additional injections without consuming the inference
budget. Agreement with one observed route is not proof that advice improves
the primary model.

## Artifacts

- model:
  `models/arc3_counterfactual_direction_effect_trees_v4.json`;
- small private dataset:
  `kaggle_datasets/arc3_counterfactual_direction_trees_v1`;
- proposed private Kaggle dataset:
  `intoxicatinglips/arc3-counterfactual-direction-trees-v1`;
- candidate:
  `kaggle_kernels/arc3_tree_direction_advisor`;
- kernel ref:
  `intoxicatinglips/arc3-tree-direction-advisor`.

Candidate notebook SHA-256 after the activation-gate revision:
`4a6c7d979262b62ac31961d7cd2399aa6fbb5658f49c9ffb5bd3f87cc8f6699a`.

The candidate manifest explicitly marks kernel push, remote dev, and scoring as
unauthorized. No dev kernel has been created or pushed.

An additional game-balanced tree improved combined OOF top-1 to `93.05%` but
reduced Skyfall OOD top-2 recall from `100%` to `95.65%`. Because the deployed
interface supplies two candidates, the original `v4` tree is retained for its
stronger independent top-2 safety.

An action-conditioned geometry feature experiment was also rejected. It raised
aggregate top-1 by only `0.30pp`, reduced top-2 by `0.60pp`, reduced Skyfall
top-2 to `97.10%`, and regressed `cd82` and `g50t`. Full evidence is in
`ARC3_DIRECTION_GEOMETRY_FEATURE_EXPERIMENT_20261030.json`.

A higher no-op training weight (`2`) improved single-seed top-1, but reduced
Skyfall top-2 from `100%` to `95.65%`. A safer follow-up kept the v4 top-two
set unchanged and used the weight-2 model only to reorder it. Five-seed
confirmation reduced the apparent gain to `+0.15pp` no-op top-1, with only one
of four no-op-bearing folds improving. That treatment was rejected. The v4
model and candidate-set-preserving behavior remain unchanged. Evidence:
`ARC3_TREE_SAFE_REORDER_CONFIRMATION_20261030.json`.

A matched weak-model prompt proxy also failed the game-balanced criterion.
Qwen3-1.7B was run twice over the same 134 no-op states with greedy decoding:

- sample-weighted action accuracy improved from `36.57%` to `67.16%`;
- game-macro accuracy fell from `48.34%` to `35.07%`;
- paired game W/T/L was `1/3/2`;
- invalid outputs were zero in both arms;
- treatment top-two adherence was `50.75%`.

This does not establish a production regression because Qwen3-1.7B is not the
deployed Flash-Next policy. It does reject further prompt strengthening without
a production-matched test. Evidence:
`ARC3_TREE_PROMPT_PROXY_QWEN_20261030.json`.

## Claim boundary

The tree predicts an action that immediately changes the current board/level.
That is not proof of durable route progress or a complete-game RHAE gain.
