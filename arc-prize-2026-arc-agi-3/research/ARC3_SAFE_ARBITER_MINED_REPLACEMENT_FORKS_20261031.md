# ARC3 Safe-Arbiter Replacement Fork Audit

Recorded: `2026-10-31T04:42:16.636812+00:00`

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
| `cache_safe_v11_ar25_action_25` | 0.308380 | None | -3 | -3 |
| `h84_ar25_action_20` | 0.305419 | None | -5 | -5 |
| `h87_v1_ar25_action_22` | 0.318689 | 244 | +0 | +0 |
| `h87_v2_ar25_action_25` | 0.318689 | None | -6 | -6 |
| `h87_v3_ar25_action_22` | 0.306336 | None | -5 | -5 |
| `h87_v4_ar25_action_39` | 0.336544 | None | -6 | -5 |
| `h87_v7_ar25_action_18` | 0.319916 | None | -6 | -6 |
| `h87_v8_ar25_action_26` | 0.317070 | None | -6 | -6 |
| `memory_off_ar25_action_30` | 0.323108 | None | -4 | -4 |
| `memory_on_ar25_action_19` | 0.318689 | None | -4 | -4 |
| `memory_v3_ar25_action_19` | 0.318689 | None | -4 | -4 |
| `memory_v3_retry_ar25_action_19` | 0.318689 | None | -4 | -4 |

### `cache_safe_v11_ar25_action_25`

`UP` -> `RIGHT` at action `25`; suffix `108` actions.

Logical rejoin: `replacement_shortcut`; requested extra `['RIGHT']`, replacement extra `[]`.

| Horizon | Same complete state | Score req -> repl | Level req -> repl | Terminal req -> repl |
|---:|---|---:|---:|---|
| 0 | no | 1 -> 1 | 1 -> 1 | GameState.NOT_FINISHED -> GameState.NOT_FINISHED |
| 1 | no | 1 -> 1 | 1 -> 1 | GameState.NOT_FINISHED -> GameState.NOT_FINISHED |
| 4 | no | 1 -> 1 | 1 -> 1 | GameState.NOT_FINISHED -> GameState.NOT_FINISHED |
| 12 | no | 2 -> 1 | 2 -> 1 | GameState.NOT_FINISHED -> GameState.NOT_FINISHED |
| 32 | no | 2 -> 1 | 2 -> 1 | GameState.NOT_FINISHED -> GameState.NOT_FINISHED |
| 108 | no | 4 -> 1 | 4 -> 1 | GameState.NOT_FINISHED -> GameState.GAME_OVER |

### `h84_ar25_action_20`

`UP` -> `RIGHT` at action `20`; suffix `203` actions.

Logical rejoin: `replacement_shortcut`; requested extra `['RIGHT']`, replacement extra `[]`.

| Horizon | Same complete state | Score req -> repl | Level req -> repl | Terminal req -> repl |
|---:|---|---:|---:|---|
| 0 | no | 1 -> 1 | 1 -> 1 | GameState.NOT_FINISHED -> GameState.NOT_FINISHED |
| 1 | no | 1 -> 1 | 1 -> 1 | GameState.NOT_FINISHED -> GameState.NOT_FINISHED |
| 4 | no | 1 -> 1 | 1 -> 1 | GameState.NOT_FINISHED -> GameState.NOT_FINISHED |
| 12 | no | 2 -> 1 | 2 -> 1 | GameState.NOT_FINISHED -> GameState.NOT_FINISHED |
| 32 | no | 2 -> 1 | 2 -> 1 | GameState.NOT_FINISHED -> GameState.NOT_FINISHED |
| 203 | no | 6 -> 1 | 6 -> 1 | GameState.NOT_FINISHED -> GameState.GAME_OVER |

### `h87_v1_ar25_action_22`

`UP` -> `RIGHT` at action `22`; suffix `244` actions.

Logical rejoin: `replacement_shortcut`; requested extra `['RIGHT']`, replacement extra `[]`.

| Horizon | Same complete state | Score req -> repl | Level req -> repl | Terminal req -> repl |
|---:|---|---:|---:|---|
| 0 | no | 1 -> 1 | 1 -> 1 | GameState.NOT_FINISHED -> GameState.NOT_FINISHED |
| 1 | no | 1 -> 1 | 1 -> 1 | GameState.NOT_FINISHED -> GameState.NOT_FINISHED |
| 4 | no | 1 -> 1 | 1 -> 1 | GameState.NOT_FINISHED -> GameState.NOT_FINISHED |
| 12 | no | 2 -> 1 | 2 -> 1 | GameState.NOT_FINISHED -> GameState.NOT_FINISHED |
| 32 | no | 2 -> 2 | 2 -> 2 | GameState.NOT_FINISHED -> GameState.NOT_FINISHED |
| 244 | yes | 8 -> 8 | 7 -> 7 | GameState.WIN -> GameState.WIN |

### `h87_v2_ar25_action_25`

`UP` -> `RIGHT` at action `25`; suffix `232` actions.

Logical rejoin: `replacement_shortcut`; requested extra `['RIGHT']`, replacement extra `[]`.

| Horizon | Same complete state | Score req -> repl | Level req -> repl | Terminal req -> repl |
|---:|---|---:|---:|---|
| 0 | no | 1 -> 1 | 1 -> 1 | GameState.NOT_FINISHED -> GameState.NOT_FINISHED |
| 1 | no | 1 -> 1 | 1 -> 1 | GameState.NOT_FINISHED -> GameState.NOT_FINISHED |
| 4 | no | 1 -> 1 | 1 -> 1 | GameState.NOT_FINISHED -> GameState.NOT_FINISHED |
| 12 | no | 2 -> 1 | 2 -> 1 | GameState.NOT_FINISHED -> GameState.NOT_FINISHED |
| 32 | no | 2 -> 1 | 2 -> 1 | GameState.NOT_FINISHED -> GameState.NOT_FINISHED |
| 232 | no | 7 -> 1 | 7 -> 1 | GameState.NOT_FINISHED -> GameState.GAME_OVER |

### `h87_v3_ar25_action_22`

`UP` -> `RIGHT` at action `22`; suffix `196` actions.

Logical rejoin: `replacement_shortcut`; requested extra `['RIGHT']`, replacement extra `[]`.

| Horizon | Same complete state | Score req -> repl | Level req -> repl | Terminal req -> repl |
|---:|---|---:|---:|---|
| 0 | no | 1 -> 1 | 1 -> 1 | GameState.NOT_FINISHED -> GameState.NOT_FINISHED |
| 1 | no | 1 -> 1 | 1 -> 1 | GameState.NOT_FINISHED -> GameState.NOT_FINISHED |
| 4 | no | 1 -> 1 | 1 -> 1 | GameState.NOT_FINISHED -> GameState.NOT_FINISHED |
| 12 | no | 1 -> 1 | 1 -> 1 | GameState.NOT_FINISHED -> GameState.NOT_FINISHED |
| 32 | no | 2 -> 1 | 2 -> 1 | GameState.NOT_FINISHED -> GameState.NOT_FINISHED |
| 196 | no | 6 -> 1 | 6 -> 1 | GameState.NOT_FINISHED -> GameState.GAME_OVER |

### `h87_v4_ar25_action_39`

`UP` -> `RIGHT` at action `39`; suffix `291` actions.

Logical rejoin: `replacement_shortcut`; requested extra `['RIGHT']`, replacement extra `[]`.

| Horizon | Same complete state | Score req -> repl | Level req -> repl | Terminal req -> repl |
|---:|---|---:|---:|---|
| 0 | no | 1 -> 1 | 1 -> 1 | GameState.NOT_FINISHED -> GameState.NOT_FINISHED |
| 1 | no | 1 -> 1 | 1 -> 1 | GameState.NOT_FINISHED -> GameState.NOT_FINISHED |
| 4 | no | 1 -> 1 | 1 -> 1 | GameState.NOT_FINISHED -> GameState.NOT_FINISHED |
| 12 | no | 1 -> 1 | 1 -> 1 | GameState.NOT_FINISHED -> GameState.NOT_FINISHED |
| 32 | no | 2 -> 2 | 2 -> 2 | GameState.NOT_FINISHED -> GameState.NOT_FINISHED |
| 291 | no | 8 -> 2 | 7 -> 2 | GameState.WIN -> GameState.GAME_OVER |

### `h87_v7_ar25_action_18`

`UP` -> `RIGHT` at action `18`; suffix `228` actions.

Logical rejoin: `replacement_shortcut`; requested extra `['RIGHT']`, replacement extra `[]`.

| Horizon | Same complete state | Score req -> repl | Level req -> repl | Terminal req -> repl |
|---:|---|---:|---:|---|
| 0 | no | 1 -> 1 | 1 -> 1 | GameState.NOT_FINISHED -> GameState.NOT_FINISHED |
| 1 | no | 1 -> 1 | 1 -> 1 | GameState.NOT_FINISHED -> GameState.NOT_FINISHED |
| 4 | no | 1 -> 1 | 1 -> 1 | GameState.NOT_FINISHED -> GameState.NOT_FINISHED |
| 12 | no | 1 -> 1 | 1 -> 1 | GameState.NOT_FINISHED -> GameState.NOT_FINISHED |
| 32 | no | 2 -> 1 | 2 -> 1 | GameState.NOT_FINISHED -> GameState.NOT_FINISHED |
| 228 | no | 7 -> 1 | 7 -> 1 | GameState.NOT_FINISHED -> GameState.GAME_OVER |

### `h87_v8_ar25_action_26`

`UP` -> `RIGHT` at action `26`; suffix `209` actions.

Logical rejoin: `replacement_shortcut`; requested extra `['RIGHT']`, replacement extra `[]`.

| Horizon | Same complete state | Score req -> repl | Level req -> repl | Terminal req -> repl |
|---:|---|---:|---:|---|
| 0 | no | 1 -> 1 | 1 -> 1 | GameState.NOT_FINISHED -> GameState.NOT_FINISHED |
| 1 | no | 1 -> 1 | 1 -> 1 | GameState.NOT_FINISHED -> GameState.NOT_FINISHED |
| 4 | no | 1 -> 1 | 1 -> 1 | GameState.NOT_FINISHED -> GameState.NOT_FINISHED |
| 12 | no | 2 -> 1 | 2 -> 1 | GameState.NOT_FINISHED -> GameState.NOT_FINISHED |
| 32 | no | 2 -> 1 | 2 -> 1 | GameState.NOT_FINISHED -> GameState.NOT_FINISHED |
| 209 | no | 7 -> 1 | 7 -> 1 | GameState.NOT_FINISHED -> GameState.GAME_OVER |

### `memory_off_ar25_action_30`

`UP` -> `RIGHT` at action `30`; suffix `115` actions.

Logical rejoin: `replacement_shortcut`; requested extra `['RIGHT']`, replacement extra `[]`.

| Horizon | Same complete state | Score req -> repl | Level req -> repl | Terminal req -> repl |
|---:|---|---:|---:|---|
| 0 | no | 1 -> 1 | 1 -> 1 | GameState.NOT_FINISHED -> GameState.NOT_FINISHED |
| 1 | no | 1 -> 1 | 1 -> 1 | GameState.NOT_FINISHED -> GameState.NOT_FINISHED |
| 4 | no | 1 -> 1 | 1 -> 1 | GameState.NOT_FINISHED -> GameState.NOT_FINISHED |
| 12 | no | 1 -> 1 | 1 -> 1 | GameState.NOT_FINISHED -> GameState.NOT_FINISHED |
| 32 | no | 2 -> 1 | 2 -> 1 | GameState.NOT_FINISHED -> GameState.NOT_FINISHED |
| 115 | no | 5 -> 1 | 5 -> 1 | GameState.NOT_FINISHED -> GameState.NOT_FINISHED |

### `memory_on_ar25_action_19`

`UP` -> `RIGHT` at action `19`; suffix `119` actions.

Logical rejoin: `replacement_shortcut`; requested extra `['RIGHT']`, replacement extra `[]`.

| Horizon | Same complete state | Score req -> repl | Level req -> repl | Terminal req -> repl |
|---:|---|---:|---:|---|
| 0 | no | 1 -> 1 | 1 -> 1 | GameState.NOT_FINISHED -> GameState.NOT_FINISHED |
| 1 | no | 1 -> 1 | 1 -> 1 | GameState.NOT_FINISHED -> GameState.NOT_FINISHED |
| 4 | no | 1 -> 1 | 1 -> 1 | GameState.NOT_FINISHED -> GameState.NOT_FINISHED |
| 12 | no | 2 -> 1 | 2 -> 1 | GameState.NOT_FINISHED -> GameState.NOT_FINISHED |
| 32 | no | 2 -> 1 | 2 -> 1 | GameState.NOT_FINISHED -> GameState.NOT_FINISHED |
| 119 | no | 5 -> 1 | 5 -> 1 | GameState.NOT_FINISHED -> GameState.GAME_OVER |

### `memory_v3_ar25_action_19`

`UP` -> `RIGHT` at action `19`; suffix `121` actions.

Logical rejoin: `replacement_shortcut`; requested extra `['RIGHT']`, replacement extra `[]`.

| Horizon | Same complete state | Score req -> repl | Level req -> repl | Terminal req -> repl |
|---:|---|---:|---:|---|
| 0 | no | 1 -> 1 | 1 -> 1 | GameState.NOT_FINISHED -> GameState.NOT_FINISHED |
| 1 | no | 1 -> 1 | 1 -> 1 | GameState.NOT_FINISHED -> GameState.NOT_FINISHED |
| 4 | no | 1 -> 1 | 1 -> 1 | GameState.NOT_FINISHED -> GameState.NOT_FINISHED |
| 12 | no | 1 -> 1 | 1 -> 1 | GameState.NOT_FINISHED -> GameState.NOT_FINISHED |
| 32 | no | 2 -> 1 | 2 -> 1 | GameState.NOT_FINISHED -> GameState.NOT_FINISHED |
| 121 | no | 5 -> 1 | 5 -> 1 | GameState.NOT_FINISHED -> GameState.GAME_OVER |

### `memory_v3_retry_ar25_action_19`

`UP` -> `RIGHT` at action `19`; suffix `121` actions.

Logical rejoin: `replacement_shortcut`; requested extra `['RIGHT']`, replacement extra `[]`.

| Horizon | Same complete state | Score req -> repl | Level req -> repl | Terminal req -> repl |
|---:|---|---:|---:|---|
| 0 | no | 1 -> 1 | 1 -> 1 | GameState.NOT_FINISHED -> GameState.NOT_FINISHED |
| 1 | no | 1 -> 1 | 1 -> 1 | GameState.NOT_FINISHED -> GameState.NOT_FINISHED |
| 4 | no | 1 -> 1 | 1 -> 1 | GameState.NOT_FINISHED -> GameState.NOT_FINISHED |
| 12 | no | 1 -> 1 | 1 -> 1 | GameState.NOT_FINISHED -> GameState.NOT_FINISHED |
| 32 | no | 2 -> 1 | 2 -> 1 | GameState.NOT_FINISHED -> GameState.NOT_FINISHED |
| 121 | no | 5 -> 1 | 5 -> 1 | GameState.NOT_FINISHED -> GameState.GAME_OVER |

## Result

- Cases: `12`.
- Unique logical pre-action states: `8`.
- Converged within the full recorded suffix: `1`.
- Cases with a positive final level delta: `0`.
- Replacement shortcuts: `12`.
- Requested shortcuts: `0`.
- Mutually recoverable joins: `0`.
- No logical join within search depth: `0`.
- Diverged cases: `none`.
- Decision: `insufficient_for_dev`.

Recorded-suffix divergence and logical rejoin answer different
questions. A replacement can fail to follow the old suffix while
still landing one action earlier on the requested branch's
durable state. A dev request is not justified until the effect is
both large enough and replicated beyond this game/state family.

## Claim Boundary

The identical recorded suffix was generated after the replacement action. It is a matched compatibility test, not an unbiased branch-independent policy and not a hidden-score estimate.

