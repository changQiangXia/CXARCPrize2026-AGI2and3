# ARC2 Koushik Astra Structural Free Option

- Kernel: `intoxicatinglips/arc2-koushik-v1-astra-structural-free-option`
- Base: Koushik v1 + Astra D4 + structural V23
- Adds a duplicate-only exact-rule free option
- The rule library is MIT-0: `christopherdaleman/arc-proof-search-trm-2026-source`
- `attempt_1` is always frozen
- `attempt_2` is changed only when it already equals `attempt_1`
- Multiple distinct rule outputs abstain
- Rule failures fail open to the pre-rule submission
- Dev/scoring authorization: NOT GRANTED

Training audit for the full rule library: 310/310 unique predictions exact on the 1,000-task ARC-AGI-2 training corpus. The unlabeled test-shaped corpus has 68 unique predictions across 259 outputs; correctness is intentionally not claimed there.
