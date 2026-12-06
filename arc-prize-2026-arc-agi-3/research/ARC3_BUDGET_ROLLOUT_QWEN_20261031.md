# ARC3 budget-aware rollout proxy

Recorded: `2026-10-31T07:00:33.178588+00:00`

## Scope

- frozen Qwen3-1.7B action-selector proxy
- exact official-public low-budget states
- one deterministic rollout per state and prompt arm
- no training, submission, or hidden-game access

## Results

| Arm | Rollouts | Level completions | Completion rate | Game over | Budget exhausted | Invalid fallbacks | Mean steps |
|---|---:|---:|---:|---:|---:|---:|---:|
| `base` | 18 | 0 | 0.0000 | 9 | 9 | 0 | 5.78 |
| `budget_fact` | 18 | 1 | 0.0556 | 9 | 8 | 0 | 5.78 |
| `budget_urgent` | 18 | 0 | 0.0000 | 9 | 9 | 0 | 5.94 |
| `neutral` | 18 | 0 | 0.0000 | 9 | 9 | 0 | 5.72 |

## Claim boundary

Qwen3-1.7B closed-loop proxy on exact public low-budget states. It tests whether a budget reminder changes local completion behavior, not production Flash-Next behavior or hidden score.

