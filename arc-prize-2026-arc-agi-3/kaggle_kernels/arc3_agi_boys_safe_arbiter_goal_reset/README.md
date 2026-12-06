# ARC3 Safe Arbiter Goal Reset

- Kernel: `intoxicatinglips/arc3-agi-boys-safe-arbiter-goal-reset`
- Control: `arc3_agi_boys_tree_effect_safe_arbiter`
- Control notebook SHA-256: `6ede3ffd7af3b8fdedd8c3787d03e94861ff56154794f2f607feee9e9ae9a1cc`
- Adaptive goal reset: 60 actions only under low-entropy/high-repeat
  stagnation, otherwise the 120-action fallback
- At most 2 probes per level; no new-level/context-drain triggers
- One-action hypothesis contract with deterministic state evidence
- Probe outcome carryover and cycle/repeat safety guards
- Safe arbiter remains active
- Status: held after a negative prompt-only exact-state proxy; push/dev/scoring NOT GRANTED
