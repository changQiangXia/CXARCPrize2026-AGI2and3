# ARC-AGI-3 v4 Development Run

Status: complete - hypothesis killed

## Purpose

Validate the H2b stagnation batch limiter end to end without a competition
submission.

## Kernel

- Kernel: `intoxicatinglips/arc3-duck-d-prime-candidate`
- Private version: v4
- Accelerator: RTX PRO 6000
- Internet: disabled
- Game: `wa30`
- Runtime budget: 20 minutes after server readiness
- Worker concurrency for the dev run: one game

The public four-pass `wa30` baseline scores were `2.22`, `1.75`, `6.67`, and
`2.22`, giving mean RHAE `3.215`. Two passes reached level 2 and spent 170/162
actions there; a third reached level 3 and spent 177 actions there. This makes
the game a relevant stagnation test rather than a trivial demo.

## Change

From level 2 onward, after 120 actions or 80,000 generated tokens without a
level increase, the harness allows one action from the current batch and then
stops the rest. Hard severity is reached at 180 actions or 160,000 generated
tokens.

The guard never chooses a replacement action and never changes the model's
proposed first action.

## Preflight

- 19 local tests pass.
- The patch applies cleanly to a fresh patched D-prime source copy.
- A direct `ToolAgent._action_guard_hook` replay confirms the first action is
  allowed and the second action returns `stagnation_batch_limit`.
- The bootstrap patch, guard module, and environment switches appear exactly
  once in the private notebook.
- No local or remote model-weight training is involved.
- No competition submission has been created.

## Results

- Server ready after 514 seconds.
- The harness played two games: the automatic `ft09` warmup and `wa30`.
- `ft09`: RHAE `47.62`, 4/6 levels, 96 actions.
- `wa30`: RHAE `2.22`, 1/9 levels, 245 actions, 143,853 tokens.
- `wa30` level 1 used 57 actions; level 2 used 188 actions.
- Every `wa30` call had `batch_size=1`, so the stagnation batch limiter had
  nothing to truncate and did not activate.
- The trace already used LEFT, RIGHT, UP, DOWN, SPACE, and RESET many times, so
  an untried-action postprocessor would not solve this trajectory either.

## Decision

- Kill the batch-shortening form of H2.
- Keep the patch as documented, opt-in infrastructure.
- Disable `ARC3_STAGNATION_BATCH_LIMIT` in the local candidate default.
- Do not submit v4.
- The next experiment should target prompt/re-grounding or cross-game compute
  allocation, not action-count shaping.
