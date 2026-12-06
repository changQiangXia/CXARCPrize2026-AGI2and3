# ARC3 Fine-Tuning Preflight

Recorded:

- UTC: `2026-10-24T20:38:00Z`
- UTC+8: `2026-10-25T04:38:00+08:00`
- Revised UTC: `2026-10-25T09:39:13Z`

## Decision

Do not start LoRA, QLoRA, SFT, preference optimization, or RL yet. No training
process has been launched.

The current bottleneck is early goal judgment, but the available local path
does not yet satisfy deployability, data, or game-disjoint validation
requirements.

## Blocking preflight checks

### Target model fit

The scored candidate runs the Qwen3.8-Flash-Next 27B-family serving stack with
a large multimodal agent context. The local GPU has 32 GiB. Training that
target at the Agent's real context/TAA F tool schema is not a credible local
fit, and online compute is reserved for dev verification rather than training.

### Surrogate transfer

A smaller local checkpoint would fit, but replacing the 27B agent with a 4B
surrogate is a different base policy. A local gain would not establish a gain
for the submitted model. A tiny external goal adjudicator also has no clear
deployment budget alongside the 27B target in the 96 GiB remote stack.

### Data distribution

Available successful-only optimal routes contain almost no failed probes,
contradictions, or recovery behavior. Released successful trajectories are
small and not game-disjoint from public evaluation. Training on them naively
would teach coordinate/action memorization rather than transferable goal
selection.

Exact replay of 500 public first-level histories was used to isolate
success/failure contrast pairs at shared visible states. After requiring
unanimous winner support and no observed winning support for the failed action,
only `104` state-plus-four-action pairs remain across `10` games, concentrated
in three games. This is too narrow for preference fine-tuning and cannot
support a game-disjoint claim. See
`research/ARC3_STATE_ALIGNMENT_AUDIT_20261025.md`.

The CC BY 4.0 Kaggle GT Replays fallback contains 25 continuous human sessions
with 150 attempts and 125 resets, but only one session per game. This is useful
for reset/recovery analysis and not for independent training or validation.
`research/ARC3_GT_REPLAY_AUDIT_20261025.md` records why training remains
blocked.

The same replay audit supports an inference-time repeat guard rather than
training: exact repeats after no-op/HUD were effective only `7.3%` of the
time, versus `69.0%` after switching the exact action.

The fallback's action-effect table was also tested with leave-one-game-out
HistGradientBoosting. ROC AUC was `0.504`, AP `0.0138`, and only one of 132
positive progress events ranked top-1. The representation is rejected as a
production progress ranker; see
`research/ARC3_GT_ACTION_EFFECT_AUDIT_20261025.md`.

### Evaluation

The public-game-to-hidden relationship is weak. A fine-tune must first show:

- game-disjoint local improvement;
- no reproduction of exact public coordinates;
- preserved tool-call and action schemas;
- lower invalid-call and no-progress rates;
- paired improvement on at least eight held-out game passes.

## Conditions required before training starts

1. A concrete deployable target: adapter for the exact remote model, or a
   documented fallback model small enough to serve in the same runtime.
2. A 20-step memory smoke test below 30 GiB peak GPU memory with finite loss.
3. Game-disjoint train/validation splits fixed before training.
4. At least one thousand state-level contrastive examples built from
   success/failure or counterfactual transitions, not only winning routes.
5. A tool-schema validation set and hard generation timeout.
6. A frozen evaluation command that runs one serial process.

## Early kill rules

Stop the process immediately if any condition occurs:

- OOM or memory climbing beyond the measured smoke-test envelope;
- non-finite loss in the first 20 optimizer steps;
- zero or near-zero gradient coverage on the adapter;
- more than `5%` invalid tool-call/action outputs after the first epoch;
- no held-out completion improvement after the first bounded epoch;
- gain only on games included in training;
- adapter cannot be served or merged without changing the harness contract.

If killed, inspect the actual failure category, change one variable, and restart
only after the preflight is updated.

## Next non-training work

- finish the local operator/scheduler candidate decisions;
- game-disjoint contrastive data is built and audited at
  `datasets/arc3_goal_preference_v1/`; see
  `research/ARC3_PREFERENCE_DATASET_AUDIT.md`;
- a CPU pairwise control ranker reached only `60.9%`, below the `70.6%`
  repeat-last-control heuristic, and is rejected;
- measure whether the target model family has a deployable adapter path;
- keep all existing-rule inference candidates as the primary score path until
  training clears the gates above.
