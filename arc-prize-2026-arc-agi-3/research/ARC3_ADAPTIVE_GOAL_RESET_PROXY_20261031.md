# ARC3 Adaptive Goal-Reset Local Proxy

- Benchmark SHA-256: `95ad9c4f98fe65b5639f86221a13164420b6cba75b85777eb323403bc8c371d4`
- Model: `/root/autodl-tmp/arc-prize-2026-arc-agi-3/models/arc3_qwen3_1_7b_action_advisor_final_merged`
- Checkpoints: `7`
- Maximum continuation actions: `20`

## Paired result

| Metric | Base | Reset | Delta |
|---|---:|---:|---:|
| Level completions | 0 | 0 | +0 |
| Board-change fraction | 0.907 | 0.907 | +0.000 |
| Escape level completions | 0 | 0 | +0 |

First-action divergence: `0` of `7` pairs.
Invalid-choice increase: `0`.

## Pair detail

| Game | Run | Level | Base levels | Reset levels | Escape levels | Tree levels | Base changes | Reset changes | Escape changes | Tree changes |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `tr87-cd924810` | 21 | 1 | 1 | 1 | 1 | - | 20 | 20 | 20 | - |
| `tr87-cd924810` | 46 | 1 | 1 | 1 | 1 | - | 20 | 20 | 20 | - |
| `tr87-cd924810` | 146 | 1 | 1 | 1 | 1 | - | 20 | 20 | 20 | - |
| `tr87-cd924810` | 171 | 1 | 1 | 1 | 1 | - | 20 | 20 | 20 | - |
| `tr87-cd924810` | 196 | 1 | 1 | 1 | 1 | - | 20 | 20 | 20 | - |
| `tr87-cd924810` | 221 | 1 | 1 | 1 | 1 | - | 20 | 20 | 20 | - |
| `wa30-ee6fef47` | 99 | 1 | 1 | 1 | 1 | - | 7 | 7 | 16 | - |

Both arms replay the identical 60-action prefix on the exact public environment. This local Qwen3-1.7B panel tests whether the reset changes behavior; it does not estimate Flash-Next or hidden-test score.

## Decision

- prompt-only reset changed `0/7` first actions and gained `0` levels;
- the forced distinct-probe diagnostic changed `7/7` first actions and raised
  board-change fraction from `0.907` to `0.971`, but still gained `0` levels;
- neither arm is eligible for dev.

The negative result rejects a prompt-only checkbox as sufficient evidence.
Any later goal-reset experiment must include a deterministic action-changing
mechanism or a materially different model-side intervention, and must show
level completion rather than board motion.
