# ARC3 quota-blocked dev retry queue

Recorded:

- UTC: `2026-10-30T18:31:22Z`
- UTC+8: `2026-10-31T02:31:22+08:00`

## Remembered failed dev

The user-reported dev blocked by the platform time quota is:

- candidate: `kaggle_kernels/arc3_agi_boys_tree_system_prior`;
- kernel: `intoxicatinglips/arc3-agi-boys-tree-system-prior`;
- notebook SHA-256:
  `af3c6ed6a1c7bd500e78d29f7db64a55a0739f345a82739439d29de9a163a251`;
- base: exact AGI Boys v83;
- treatment: bounded top-two tree prior in the system message;
- min margin: `0.04`;
- MOUSE-last abstain: enabled;
- non-SPACE second reorder: enabled;
- no-action execution; fail-open.

At the recorded time, the kernel ref is not accessible from the account and
there is no local remote-output directory for it. This is consistent with the
push not producing a runnable version because the remaining platform quota was
insufficient. Do not silently substitute another kernel when the quota
refreshes.

This target is distinct from `intoxicatinglips/arc3-qwen-action-advisor`, whose
version 8 did reach `KernelWorkerStatus.COMPLETE`.

## Current successor

Updated at UTC `2026-10-30T20:45:00Z` /
UTC+8 `2026-10-31T04:45:00+08:00`.

The strongest validated local successor is now:

- `kaggle_kernels/arc3_agi_boys_tree_effect_safe_arbiter`;
- kernel:
  `intoxicatinglips/arc3-agi-boys-tree-effect-safe-arbiter`;
- notebook SHA-256:
  `6ede3ffd7af3b8fdedd8c3787d03e94861ff56154794f2f607feee9e9ae9a1cc`;
- retains the tiered system-message effect prior;
- for one primitive action, uses safe tree top-1 before execution when tree
  margin is `>= 0.25` and the model chose a different action, or when the
  request repeats the preceding confirmed no-op;
- production-eligible Qwen batch=1 proxy:
  game-macro `79.94% -> 92.12%`, `6 wins / 7 ties / 0 losses`,
  bootstrap 95% `[0.02581, 0.23958]`;
- batch=4 cross-check: `+10.72pp`, `6 wins / 7 ties / 0 losses`;
- independent checkpoint: `+58.24pp`, `11 wins / 2 ties / 0 losses`;
- thresholds `0.25`, `0.30`, and `0.35` each retain zero primary losses;
- independent v5 tree agrees with all v4 arbiter top-1 choices:
  primary `33/33`, batch-4 `33/33`, independent checkpoint `160/160`;
- high-confidence top-1 on dense Skyfall OOD:
  `197` states at `96.45%`; independent holdout `21` states at `90.48%`;
- actual AGI Boys `ToolAgent` runtime contract and validator pass;
- full ARC3 regression `719 passed, 6 subtests passed`.

The preceding repeat-only fallback remains:

- `kaggle_kernels/arc3_agi_boys_tree_effect_repeat_fallback`;
- kernel:
  `intoxicatinglips/arc3-agi-boys-tree-effect-repeat-fallback`;
- notebook SHA-256:
  `b4580412366ae6017df6775dde818394dd5201f4cb64a1c4c647ac915db47040`;
- retains the tiered system-message effect prior;
- adds one action-level safety backstop: replace a single requested repeat of
  the immediately preceding confirmed no-op with the safe tree top-1 action;
- production-eligible Qwen proxy:
  game-macro `79.94% -> 81.22%`, `1 win / 12 ties / 0 losses`,
  bootstrap 95% `[0, 0.03846]`;
- all 86 observed repeat requests had a board-changing tree top-1 and none of
  the repeated actions changed the board;
- validator and actual AGI Boys `ToolAgent` runtime contract pass;
- full ARC3 regression `703 passed, 6 subtests passed`.

A second, shadow-only challenger is prepared for an optional matched dev lane:

- `kaggle_kernels/arc3_agi_boys_tree_effect_safe_arbiter_checked_plan`;
- kernel:
  `intoxicatinglips/arc3-agi-boys-tree-effect-safe-arbiter-checked-plan`;
- notebook SHA-256:
  `99d9c80d62b545d14831e3d759e205a7812c12b8f60dae36806658d43d302bc9`;
- exact control: `arc3_agi_boys_tree_effect_safe_arbiter`;
- single treatment: enable the existing harness switch
  `ARC3_STEP_VERIFICATION_HINT=1`;
- source evidence is public self-report plus the exhaustively tested harness
  addendum, not an isolated AGI Boys result;
- validator and real prompt rendering pass;
- promotion requires a matched dev gain of at least `1.0` RHAE point, no lost
  full win, and no game losing two or more levels.

If that soft-hint arm is useful enough to justify a third shadow candidate,
the next paired step is:

- control:
  `kaggle_kernels/arc3_agi_boys_tree_effect_safe_arbiter_checked_plan`;
- helper treatment:
  `kaggle_kernels/arc3_agi_boys_tree_effect_safe_arbiter_checked_plan_helper`;
- kernel:
  `intoxicatinglips/arc3-agi-boys-safe-arbiter-checked-plan-helper`;
- notebook SHA-256:
  `7234c7514cb4445a311ed29dbbda46f3f9150933693d1c43e7a3f807b02eedb1`;
- adds a persistent `checked_plan(actions, expectations, observe,
  max_steps=64)` sandbox helper;
- real `run_sandboxed_python` execution, retained-function restoration, and
  mismatch/terminal refusal tests pass;
- one combined real `ToolAgent` instance verifies tree prior, safe arbiter,
  prompt restoration, helper guidance, and retained-source coexistence;
- promotion requires the same `+1 RHAE`, no lost full-win, and no
  two-level-loss gates, plus evidence that the model actually called it.

Cross-family public evidence keeps this ordering conservative:

- controlled Duck experiments report wide run-to-run variance and most added
  layers at or below baseline;
- the model often ignores a world-model/tool scaffold even when it is present;
- animation and lexicon-view tools showed weak or null score effects;
- therefore checked-plan must show actual calls at informative moments, and a
  one-point mean difference in a single dev pass is not sufficient by itself.

Audit:
`research/ARC3_PUBLIC_DISCUSSION_MECHANISM_AUDIT_20261031.md`.

Its immediate predecessor remains:

- `kaggle_kernels/arc3_agi_boys_tree_effect_prior`;
- kernel: `intoxicatinglips/arc3-agi-boys-tree-effect-prior`;
- notebook SHA-256:
  `7bc557d26d5f880b05a80c2f34cd972fc5c96ffdc057ad55c7074196d4b59c41`;
- matched proxy: game-macro `48.34% -> 75.41%`, `2 wins / 4 ties /
  0 losses`, bootstrap 95% `[0, 0.6040]`;
- independent checkpoint: `+11.13pp`, `3 wins / 3 ties / 0 losses`;
- expanded semantic-noop proxy: 191 states / 13 games,
  production-matched batch=1 `43.26% -> 78.36%`, `+35.10pp`,
  `10 wins / 3 ties / 0 losses`, bootstrap 95% `[0.2080, 0.5048]`;
- batch=4 cross-check: `48.39% -> 81.11%`, `9 wins / 4 ties / 0 losses`;
- expanded independent checkpoint: `+13.26pp`,
  `7 wins / 5 ties / 1 loss`;
- tiered prompt threshold: short at margin `>= 0.20`, long below.

If the safe-arbiter successor is still frozen when the user announces quota
refresh, the next dev request should target it. The old system-prior identity
remains recorded so the retry history is not lost.

## Retry policy

Wait for the user's explicit quota-refresh notice. A retry requires:

1. re-run the static validator and full ARC3 suite;
2. verify that no stronger candidate has superseded it;
3. request approval for the exact kernel/version action if the selected
   candidate differs from this record;
4. never submit scoring without separate authorization.

Execution-ready handoff:
`research/ARC3_NEXT_DEV_HANDOFF_20261031.md`.
