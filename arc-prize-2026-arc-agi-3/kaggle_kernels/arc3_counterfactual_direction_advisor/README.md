# ARC3 Counterfactual Direction Advisor

- Kernel: `intoxicatinglips/arc3-counterfactual-direction-advisor`
- Control: `arc3_adaptive_toolkit_click_guard`
- Model dataset: `intoxicatinglips/arc3-qwen-counterfactual-direction-v2`
- Device: CPU, four threads, BF16
- Advice: top two legal actions, advisory only
- Trigger: observed no-op or repeated visible state
- Limits: 6 calls/game, 2 calls/level, 12s cooldown
- Failure behavior: lazy load and inference fail open
- Push/dev/scoring authorization: NOT GRANTED
