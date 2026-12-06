# ARC3 Tree Direction Advisor

- Kernel: `intoxicatinglips/arc3-tree-direction-advisor`
- Control: `arc3_adaptive_toolkit_click_guard`
- Tree dataset: `intoxicatinglips/arc3-counterfactual-direction-trees-v1`
- Tree model: `arc3_counterfactual_direction_effect_trees_v4.json`
- Runtime: pure NumPy, no LLM or GPU allocation
- Advice: top two legal actions, advisory only
- Trigger: observed no-op or repeated visible state
- Margin: top-1 minus top-2 >= 0.04
- Limits: 6 calls/game, 2 calls/level, 12s cooldown
- Failure behavior: fail open
- Push/dev/scoring authorization: NOT GRANTED
