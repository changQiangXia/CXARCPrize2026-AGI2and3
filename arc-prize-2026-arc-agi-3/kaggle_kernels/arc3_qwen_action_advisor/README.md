# ARC3 Qwen Action Advisor

- Kernel: `intoxicatinglips/arc3-qwen-action-advisor`
- Control: `arc3_adaptive_toolkit_click_guard`
- Control notebook SHA-256: `4f0f63d39b6365de61ec36f253310e8645f76915cc454aaf98028f114c5ab8ee`
- Adapter dataset: `intoxicatinglips/arc3-qwen3-1-7b-action-advisor-v1`
- Runtime deps dataset: `intoxicatinglips/arc3-qwen-advisor-deps-v1`
- Trigger: observed no-op or repeated visible state
- Advice: one legal primitive action, advisory only
- Device: CPU, four threads, BF16
- Selection: first-token action margin >= 0.50
- Evidence veto: refuse actions previously seen as no-op/game-over
- Limits: 6 calls/game, 2 calls/level, 12s cooldown
- Failure behavior: lazy load and inference fail open
- No scoring submission is authorized by this artifact alone
