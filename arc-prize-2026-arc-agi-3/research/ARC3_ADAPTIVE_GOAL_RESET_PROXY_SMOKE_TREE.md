# ARC3 Adaptive Goal-Reset Local Proxy

- Benchmark SHA-256: `95ad9c4f98fe65b5639f86221a13164420b6cba75b85777eb323403bc8c371d4`
- Model: `/root/autodl-tmp/arc-prize-2026-arc-agi-3/models/arc3_qwen3_1_7b_action_advisor_final_merged`
- Checkpoints: `2`
- Maximum continuation actions: `5`

## Paired result

| Metric | Base | Reset | Delta |
|---|---:|---:|---:|
| Level completions | 0 | 0 | +0 |
| Board-change fraction | 0.700 | 0.700 | +0.000 |
| Escape level completions | 0 | 0 | +0 |
| Tree-reset level completions | 0 | 0 | +0 |
| Tree-reset board-change fraction | 0.700 | 0.700 | +0.000 |
| Escape board-change fraction | 0.700 | 1.000 | +0.300 |

First-action divergence: `0` of `2` pairs.
Invalid-choice increase: `0`.

## Pair detail

| Game | Run | Level | Base levels | Reset levels | Escape levels | Tree levels | Base changes | Reset changes | Escape changes | Tree changes |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `tr87-cd924810` | 21 | 1 | 1 | 1 | 1 | 1 | 5 | 5 | 5 | 5 |
| `wa30-ee6fef47` | 99 | 1 | 1 | 1 | 1 | 1 | 2 | 2 | 5 | 2 |

Both arms replay the identical 60-action prefix on the exact public environment. This local Qwen3-1.7B panel tests whether the reset changes behavior; it does not estimate Flash-Next or hidden-test score.
