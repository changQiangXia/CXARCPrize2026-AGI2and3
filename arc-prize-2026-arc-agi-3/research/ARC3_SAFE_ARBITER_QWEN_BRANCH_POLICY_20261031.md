# ARC3 Safe-Arbiter Branch Policy Audit

Recorded: `2026-10-31T04:44:53.140132+00:00`

## Protocol

- Restore the exact pre-action native environment.
- Apply the requested action on one branch and the replacement on the
  other.
- Let the same frozen Qwen3-1.7B LoRA policy observe and choose every
  subsequent primitive action independently on each branch.
- Automatically reset a branch after `GAME_OVER` and continue.

| Case | Requested score/level | Replacement score/level | Level delta | Deaths req/repl |
|---|---:|---:|---:|---:|
| `sc25_action_2_up_to_right` | 0/0 | 0/0 | +0 | 0/0 |
| `ar25_action_22_space_to_right` | 1/1 | 1/1 | +0 | 0/0 |
| `sc25_action_54_left_to_up` | 2/2 | 2/2 | +0 | 0/0 |

## Result

- Cases: `3`.
- Replacement wins/ties/losses: `0/3/0`.
- Mean level delta: `+0.000`.
- Decision: `insufficient_for_dev`.

The local Qwen3-1.7B LoRA is an independent continuation surrogate trained by imitation on public traces. It is not the production Qwen3.8-Flash-Next policy and does not estimate hidden score. Complete-game capability of this policy is unproven.

