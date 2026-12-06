# ARC3 Safe Arbiter Dynamic Checked Plan

- Kernel: `intoxicatinglips/arc3-agi-boys-safe-arbiter-dynamic-checked-plan`
- Control: `arc3_agi_boys_tree_effect_safe_arbiter`
- Control notebook SHA-256: `6ede3ffd7af3b8fdedd8c3787d03e94861ff56154794f2f607feee9e9ae9a1cc`
- Adds persistent `checked_plan(actions, expectations, observe, max_steps=64)` sandbox helper
- Helper guidance is appended only on tree-trigger turns and removed from novel/non-trigger system prompts
- No global `ARC3_STEP_VERIFICATION_HINT` change
- Safe arbiter, tree model, model serving, scheduler, and launch remain unchanged
- Status: next-dev challenger pending user approval
- Push/dev/scoring authorization: NOT GRANTED
