# ARC3 Safe-Arbiter Replacement Fork Audit

Recorded: `2026-10-31T04:41:55.247579+00:00`

## Method

- Replay every recorded prefix in the exact native public engine.
- Deep-copy the verified pre-action environment.
- Execute the requested action on one copy and the safe-arbiter
  replacement on the other.
- Continue both copies with the identical recorded action suffix.
- Compare boards, complete pickle state, score, level, terminal state,
  action count, and available actions.

This is a matched compatibility audit. The suffix was chosen after the
replacement action, so it is not a hidden-score estimate.

## Checks

- Artifact records valid: `True`
- Exact prefix replays: `True`
- Declared recorded branches match event boards: `True`
- Logical rejoin search depth per branch: `2`

## Cases

| Case | Margin | Converged at | Final score delta | Final level delta |
|---|---:|---:|---:|---:|
| `sc25_action_2_up_to_right` | 0.365260 | 1 | +0 | +0 |
| `ar25_action_22_space_to_right` | 0.318689 | None | +5 | +5 |
| `sc25_action_54_left_to_up` | 0.295139 | 4 | +0 | +0 |

### `sc25_action_2_up_to_right`

`UP` -> `RIGHT` at action `2`; suffix `326` actions.

Logical rejoin: `mutually_recoverable`; requested extra `['DOWN']`, replacement extra `['DOWN']`.

| Horizon | Same complete state | Score req -> repl | Level req -> repl | Terminal req -> repl |
|---:|---|---:|---:|---|
| 0 | no | 0 -> 0 | 0 -> 0 | GameState.NOT_FINISHED -> GameState.NOT_FINISHED |
| 1 | yes | 0 -> 0 | 0 -> 0 | GameState.NOT_FINISHED -> GameState.NOT_FINISHED |
| 4 | yes | 0 -> 0 | 0 -> 0 | GameState.NOT_FINISHED -> GameState.NOT_FINISHED |
| 12 | yes | 0 -> 0 | 0 -> 0 | GameState.NOT_FINISHED -> GameState.NOT_FINISHED |
| 32 | yes | 0 -> 0 | 0 -> 0 | GameState.NOT_FINISHED -> GameState.NOT_FINISHED |
| 326 | yes | 6 -> 6 | 5 -> 5 | GameState.WIN -> GameState.WIN |

### `ar25_action_22_space_to_right`

`SPACE` -> `RIGHT` at action `22`; suffix `241` actions.

Logical rejoin: `mutually_recoverable`; requested extra `['UP', 'UNDO']`, replacement extra `['SPACE', 'UNDO']`.

| Horizon | Same complete state | Score req -> repl | Level req -> repl | Terminal req -> repl |
|---:|---|---:|---:|---|
| 0 | no | 1 -> 1 | 1 -> 1 | GameState.NOT_FINISHED -> GameState.NOT_FINISHED |
| 1 | no | 1 -> 1 | 1 -> 1 | GameState.NOT_FINISHED -> GameState.NOT_FINISHED |
| 4 | no | 1 -> 1 | 1 -> 1 | GameState.NOT_FINISHED -> GameState.NOT_FINISHED |
| 12 | no | 1 -> 1 | 1 -> 1 | GameState.NOT_FINISHED -> GameState.NOT_FINISHED |
| 32 | no | 1 -> 2 | 1 -> 2 | GameState.NOT_FINISHED -> GameState.NOT_FINISHED |
| 241 | no | 1 -> 6 | 1 -> 6 | GameState.GAME_OVER -> GameState.NOT_FINISHED |

### `sc25_action_54_left_to_up`

`LEFT` -> `UP` at action `54`; suffix `274` actions.

Logical rejoin: `mutually_recoverable`; requested extra `['RIGHT', 'DOWN']`, replacement extra `['DOWN', 'DOWN']`.

| Horizon | Same complete state | Score req -> repl | Level req -> repl | Terminal req -> repl |
|---:|---|---:|---:|---|
| 0 | no | 2 -> 2 | 2 -> 2 | GameState.NOT_FINISHED -> GameState.NOT_FINISHED |
| 1 | no | 2 -> 2 | 2 -> 2 | GameState.NOT_FINISHED -> GameState.NOT_FINISHED |
| 4 | yes | 2 -> 2 | 2 -> 2 | GameState.NOT_FINISHED -> GameState.NOT_FINISHED |
| 12 | yes | 2 -> 2 | 2 -> 2 | GameState.NOT_FINISHED -> GameState.NOT_FINISHED |
| 32 | yes | 3 -> 3 | 3 -> 3 | GameState.NOT_FINISHED -> GameState.NOT_FINISHED |
| 274 | yes | 6 -> 6 | 5 -> 5 | GameState.WIN -> GameState.WIN |

## Result

- Cases: `3`.
- Unique logical pre-action states: `3`.
- Converged within the full recorded suffix: `2`.
- Cases with a positive final level delta: `1`.
- Replacement shortcuts: `0`.
- Requested shortcuts: `0`.
- Mutually recoverable joins: `3`.
- No logical join within search depth: `0`.
- Diverged cases: `ar25_action_22_space_to_right`.
- Decision: `insufficient_for_dev`.

Recorded-suffix divergence and logical rejoin answer different
questions. A replacement can fail to follow the old suffix while
still landing one action earlier on the requested branch's
durable state. A dev request is not justified until the effect is
both large enough and replicated beyond this game/state family.

## Claim Boundary

The identical recorded suffix was generated after the replacement action. It is a matched compatibility test, not an unbiased branch-independent policy and not a hidden-score estimate.

