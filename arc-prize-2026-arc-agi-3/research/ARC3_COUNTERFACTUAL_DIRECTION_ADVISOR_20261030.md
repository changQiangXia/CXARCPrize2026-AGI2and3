# ARC3 counterfactual direction advisor

Recorded: `2026-10-30T09:40Z` / `2026-10-30T17:40+08:00`

## Why the previous advisor was replaced

The generic Qwen action-advisor experiment learned next-action imitation. In
the production trigger cohort its useful output must differ from the last
action, but game-disjoint calibration showed poor performance on exactly that
cohort:

- v7 with the loose gate regressed tu93 from 8 to 5 levels;
- v8 with a strict margin/evidence gate loaded successfully but produced zero
  injections;
- existing confidence data showed that different-from-last recommendations had
  only `8%..42%` exact action agreement, with no stable safe threshold.

The failure was therefore the training target, not just the runtime threshold.

## New one-step counterfactual dataset

Source: `datasets/arc3_public_counterfactual_v1`.

- 2,259 official-public control probes;
- 546 observable state groups;
- 516 states had at least one direction that immediately changed the board;
- states with one to three positive actions: 197;
- games: 13;
- positive-count histogram: `25 / 60 / 112` for one / two / three positives.

Artifact: `datasets/arc3_counterfactual_direction_v1`.

## Qwen adaptation

Starting point: the existing merged Qwen3-1.7B generic advisor. This is LoRA
fine-tuning from an existing checkpoint, not training a base model from
scratch.

Training:

- board represented as lossless per-row RLE;
- target selected from the observed positive action set;
- five game-disjoint folds;
- two epochs per fold;
- LoRA rank 16 on attention and MLP projections;
- no parallel training.

## Game-disjoint action ranking

| Model | Top-1 | Top-2 recall | Random-hit | Game W/T/L vs random |
|---|---:|---:|---:|---:|
| Existing generic Qwen, RLE prompt | 58.88% | 83.25% | 57.46% | 4 / 1 / 8 |
| Counterfactual LoRA OOF | 63.96% | 92.89% | 57.46% | 9 / 1 / 3 |
| Counterfactual listwise LoRA OOF, aligned production characters | 63.45% | 90.36% | 57.46% | 8 / 2 / 3 |

The matched generic-model baseline on the same aligned production-character
prompts is `57.87%` top-1 and `85.28%` top-2, with `6/0/7` game W/T/L. The
alignment fix costs about 1.5 points versus the earlier hex-color classifier,
but makes training and production board symbols identical, which is the safer
choice for hidden games.

At margin `>= 0.2`, the OOF model retains 66 states with `69.70%` top-1.
At margin `>= 0.3`, it retains 39 states with `74.36%` top-1.

For the formerly problematic `tu93`, OOF top-1 improves from `40.74%` for the
generic model to `70.37%`, above its `56.48%` random-hit baseline.

The listwise objective directly assigns probability mass across all observed
effective actions, rather than sampling one of several valid labels as a JSON
language-model target. It is selected over the single-label variant because it
improves top-1, top-2 recall, and the game-level win/tie/loss record.

## Final artifacts

- adapter:
  `models/arc3_qwen_counterfactual_direction_runtimechars_classifier_lora/final`;
- merged model:
  `models/arc3_qwen_counterfactual_direction_runtimechars_classifier_merged`;
- proposed private dataset:
  `intoxicatinglips/arc3-qwen-counterfactual-direction-v2`;
- candidate kernel folder:
  `kaggle_kernels/arc3_counterfactual_direction_advisor`;
- kernel ref:
  `intoxicatinglips/arc3-counterfactual-direction-advisor`;
- candidate manifest marks push, remote dev, and scoring as unauthorized.

## Runtime design

- CPU/BF16, four threads, so the baseline SGLang GPU allocation is unchanged;
- first-token logits over legal primitive actions;
- top-two action hint instead of one generated action;
- margin `>= 0.01`; the margin distribution is bimodal, while `0.075+` left
  only 17% coverage on the independent Skyfall panel. The low gate preserves
  activation, and the already high top-2 recall carries the safety argument;
- no-op/game-over evidence veto;
- at most six calls per game and two per level;
- 12-second cooldown;
- fail-open on model load or inference error;
- advisory text only, never action execution.

## Remaining gate

No dev or scoring submission has been made. The new model still needs a user-
approved Kaggle visible run to verify artifact mounting, activation, telemetry,
ten-stream completion, and per-game nonregression behavior.

The one-step counterfactual score is not a complete-game RHAE estimate.

## Independent Skyfall OOD check

A no-training holdout was built from the 11 Skyfall-generated games:

- 234 restored checkpoints inspected;
- 23 states retained with one to three effective actions;
- zero probe errors;
- 4 independent generated games represented.

| Model | Top-1 | Top-2 recall | Random-hit |
|---|---:|---:|---:|
| Generic action advisor | 82.61% | 100.00% | 56.30% |
| Counterfactual listwise classifier, aligned characters | 86.96% | 100.00% | 56.30% |

The aligned classifier improves top-1 over the generic model on this small OOD
panel and both models cover every positive action in their top two. It supports
the production choice to inject the top two candidates rather than one, while
remaining only a bounded prior because the panel has 23 states across four
generated games.

The public discussion warning that optimal-route SFT suffers covariate shift
matches this result: the artifact is useful as a bounded two-candidate prior,
not as a replacement policy.
