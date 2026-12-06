# ARC3 Safe Arbiter Resume Prune

- Kernel: `intoxicatinglips/arc3-agi-boys-safe-arbiter-resume-prune`
- Control: `arc3_agi_boys_tree_effect_safe_arbiter`
- Control notebook SHA-256: `6ede3ffd7af3b8fdedd8c3787d03e94861ff56154794f2f607feee9e9ae9a1cc`
- Single treatment: `ARC3_PRUNE_CONTROL_CONTEXT=1`
- Drops internally tagged resume control messages and their duplicate unchanged board images before history commit; trailing user openers are removed only for conversation-alternation repair and regenerated on the next invocation
- Retains assistant reasoning, tool calls, tool results, and executed action summaries
- Status: component evidence complete; dev NOT GRANTED
