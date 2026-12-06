# ARC3 Qwen Advisor Safe Gate

- Kernel: `intoxicatinglips/arc3-qwen-advisor-safe-gate`
- Control: `arc3_qwen_action_advisor` v8 source family
- Control notebook SHA-256: `1f58c9600535338c66b1444636bf719b890d15a8ac2556bdbcad7dbd70193ae4`
- Fixes per-game runtime identity and metric routing
- Evidence vetoes no-op/game-over actions
- First-token margin gate: `0.3` for multi-control action spaces
- Single-control spaces are skipped as non-actionable
- At most 3 advisor calls per game and 2 per level
- Status: rejected for unproven advisor attribution; dev NOT GRANTED
