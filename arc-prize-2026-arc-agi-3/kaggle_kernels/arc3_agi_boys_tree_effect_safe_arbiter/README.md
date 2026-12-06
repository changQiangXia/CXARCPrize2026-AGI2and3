# ARC3 AGI Boys Tree Effect Safe Arbiter

- Kernel: `intoxicatinglips/arc3-agi-boys-tree-effect-safe-arbiter`
- Base: `arc3_agi_boys_tree_effect_prior`
- Base notebook SHA-256: `7bc557d26d5f880b05a80c2f34cd972fc5c96ffdc057ad55c7074196d4b59c41`
- Primary mechanism: tiered system-message effect prior
- High-confidence override: one primitive action is replaced with safe tree top-1 when margin is at least `0.25` and the model chose a different action
- Safety net: also replace a single primitive action that repeats the preceding confirmed no-op
- Batches and MOUSE actions pass through unchanged
- Fail-open on malformed state or bridge failure
- Push/dev/scoring authorization: NOT GRANTED
