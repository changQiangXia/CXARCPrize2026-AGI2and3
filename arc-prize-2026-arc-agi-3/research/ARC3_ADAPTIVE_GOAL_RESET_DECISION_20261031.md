# ARC3 Adaptive Goal-Reset Decision

Recorded: `2026-10-31T03:48:21Z`

## Decision

The adaptive 60-else-120 checkpoint scheduler is retained as research
infrastructure. The prompt-only goal-reset candidate is held and must not be
pushed to dev.

## Evidence

Public 500-run action-history audit:

- fixed 120 touches 33 incomplete levels and 7 completed levels;
- adaptive 60-else-120 touches 43 incomplete levels and 13 completed levels;
- early triggers are 208, including 191 on incomplete levels and 17 on
  completed levels;
- the 60-action gate therefore remains incomplete-specific but is not a
  score-lift claim.

Exact-state local proxy:

- 7 paired incomplete `tr87` / `wa30` checkpoints;
- identical 60-action prefix replayed on the public engines;
- Qwen3-1.7B base and prompt-only reset changed `0/7` first actions;
- both arms gained `0` levels and produced identical board-change fractions
  `0.907`;
- a diagnostic forced-distinct-probe arm changed `7/7` first actions and raised
  board changes to `0.971`, but still gained `0` levels.

Runtime audit:

- the exact prompt bypass caused by the system-effect bridge's instance-level
  `_build_user_prompt` override was found and fixed;
- adaptive action was required after 60 repeated actions, not deferred to 120;
- reset prompt delivered;
- one-action contract and oversized-batch rejection passed;
- no scoring or dev action was taken.

## Consequence

The candidate
`kaggle_kernels/arc3_agi_boys_safe_arbiter_goal_reset` is marked
`held_after_negative_local_prompt_proxy`.

The next intervention must change the executed action at a stalled checkpoint
or alter the model's decision process in a way that survives deterministic
decoding. Merely adding another explanatory paragraph is insufficient.
