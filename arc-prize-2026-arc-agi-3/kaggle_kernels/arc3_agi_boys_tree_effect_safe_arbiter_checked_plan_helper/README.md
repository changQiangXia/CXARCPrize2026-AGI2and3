# ARC3 AGI Boys Checked Plan Helper

- Kernel: `intoxicatinglips/arc3-agi-boys-safe-arbiter-checked-plan-helper`
- Control: `arc3_agi_boys_tree_effect_safe_arbiter_checked_plan`
- Control notebook SHA-256: `99d9c80d62b545d14831e3d759e205a7812c12b8f60dae36806658d43d302bc9`
- Added: persistent `checked_plan(actions, expectations, observe, max_steps=64)` Python-sandbox helper
- Helper executes one action at a time and stops on refusal, terminal transition, or prediction mismatch
- Safe arbiter, tree model, model serving, scheduler, and game launch remain unchanged
- Status: shadow challenger, not preferred over safe-arbiter
- Push/dev/scoring authorization: NOT GRANTED
