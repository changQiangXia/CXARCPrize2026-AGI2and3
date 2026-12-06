# ARC3 AGI Boys tree system-prior candidate

Recorded:

- UTC: `2026-10-30T16:54:22Z`
- UTC+8: `2026-10-31T00:54:22+08:00`

## Decision

Build and freeze a conservative shadow challenger that preserves AGI Boys v83
and moves the tree top-two prior from the user prompt to the system message.

It is not scoring-ready: no remote dev has run.

## Candidate

- directory: `kaggle_kernels/arc3_agi_boys_tree_system_prior`;
- kernel: `intoxicatinglips/arc3-agi-boys-tree-system-prior`;
- notebook SHA-256:
  `af3c6ed6a1c7bd500e78d29f7db64a55a0739f345a82739439d29de9a163a251`;
- base lineage: AGI Boys v83, historical public `35.35`;
- tree module and model remain byte-exact with the existing challenger.

All AGI Boys control cells remain exact except the title. Exactly three cells
are inserted.

## Runtime bridge

The unchanged tree module first computes and injects the existing user-prompt
line. The activation bridge then:

1. removes that line from the user prompt;
2. appends `A private runtime prior ranks ...` to `_system_prompt`;
3. removes the system prior again on a non-triggered or mouse-skipped turn;
4. preserves the original system prompt on reset;
5. binds the bridge to new `ToolAgent` instances;
6. sets the tree margin to an impossible value if the bridge itself fails.

The top-two set, tree model, margin, call budget, cooldown, MOUSE gate and
non-`SPACE` reorder remain unchanged.

## Validation

The actual AGI Boys `ToolAgent` host passed:

- system prior present on history-noop trigger;
- system prior present on summary-noop trigger;
- no user-prompt prior remains;
- novel state removes the prior;
- MOUSE-last state removes/skips the prior;
- base system prompt restored;
- valid actions and tool instructions preserved;
- one inference for two injected calls;
- local bridge failure path is fail-open.

Candidate validator checks: all pass.

Full ARC3 suite: `696 passed, 6 subtests passed`.

## Claim boundary

The weak-model prompt audit found the system prior at `+2.60pp` game-macro,
`1 win / 5 ties / 0 losses`, below the pre-registered `+5pp` MDE. This candidate
is a conservative shadow, not a proven score improvement.

No Kaggle push, dev, scoring, or dataset upload was performed.

## Artifacts

- builder: `src/build_arc3_agi_boys_tree_system_prior_candidate.py`;
- host audit:
  `src/audit_arc3_agi_boys_tree_system_prior_runtime.py`;
- validator:
  `src/validate_arc3_agi_boys_tree_system_prior_candidate.py`;
- validation:
  `research/ARC3_AGI_BOYS_TREE_SYSTEM_PRIOR_VALIDATION.json`;
- host report:
  `research/ARC3_AGI_BOYS_TREE_SYSTEM_PRIOR_HOST_RUNTIME.json`.
