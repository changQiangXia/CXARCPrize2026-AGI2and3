# ARC3 tree effect prior with repeat-only hard fallback

Recorded:

- UTC: `2026-10-30T20:10:00Z`
- UTC+8: `2026-10-31T04:10:00+08:00`

## Decision

The quota-blocked dev remains:

- candidate: `kaggle_kernels/arc3_agi_boys_tree_system_prior`;
- kernel: `intoxicatinglips/arc3-agi-boys-tree-system-prior`;
- notebook SHA-256:
  `af3c6ed6a1c7bd500e78d29f7db64a55a0739f345a82739439d29de9a163a251`.

Its locally stronger successor is now:

- candidate:
  `kaggle_kernels/arc3_agi_boys_tree_effect_repeat_fallback`;
- kernel:
  `intoxicatinglips/arc3-agi-boys-tree-effect-repeat-fallback`;
- notebook SHA-256:
  `b4580412366ae6017df6775dde818394dd5201f4cb64a1c4c647ac915db47040`;
- metadata SHA-256:
  `560e02cd442ff0455abdfa389c0e25f029b87474e4eb28cc84c67a4d5d1f74bb`;
- module SHA-256:
  `e51c1446fd4580f25473127df4c97e0b3cfac0502746eaab0dc6006e84ee37ca`.

Nothing has been pushed, dev-run, or submitted for scoring.

## Mechanism

The candidate starts from `arc3_agi_boys_tree_effect_prior` and preserves its
tiered system-message effect prompt. It adds one action-level backstop:

- trigger only when one action is requested;
- the requested action must exactly repeat the immediately preceding action;
- the preceding action must have executed once and reported no visible change;
- the replacement is the already accepted safe tree top-1 candidate;
- at most one replacement is made per analyzer turn;
- MOUSE-last remains excluded by the upstream advisor gate;
- missing model, malformed state, guard failure, or bridge error fails open.

The model is still asked to reason and choose its own action. The deterministic
fallback only prevents a confirmed no-op from being immediately repeated after
the prompt already failed to redirect it.

## Proxy result

This audit adds no model generations. It reuses the matched 191-state,
13-game Qwen3-1.7B batch-size-1 report.

The production candidate only injects advice at tree margin `>= 0.04`, so the
primary comparison is restricted to the 180 eligible states:

| Arm | Sample | Game macro | W/T/L vs current |
|---|---:|---:|---:|
| base model | 36.67% | 38.50% | - |
| current tiered system prior | 89.44% | 79.94% | - |
| tiered prior + repeat fallback | **90.00%** | **81.22%** | **1/12/0** |

- game-macro delta: `+1.28pp`;
- sample delta: `+0.56pp`;
- paired game-cluster bootstrap 95%: `[0, 0.03846]`.

Across all 191 states, the base model requested the just-confirmed no-op in
`86` cells. The tree top-1 action was board-changing in `86/86`; the repeated
action itself was board-changing in `0/86`.

This is a nonregression safety backstop, not independent evidence of a large
score gain. Its bootstrap lower bound is zero and the positive change comes
from one game.

Evidence:

- `research/ARC3_TREE_EFFECT_REPEAT_FALLBACK_20261031.json`;
- `research/experiments/plans/arc3_tree_effect_repeat_fallback_plan.json`;
- `src/evaluate_arc3_tree_repeat_fallback.py`.

## Runtime validation

The actual AGI Boys `ToolAgent` class was exercised with:

- the real tiered system-message bridge;
- a mocked tree model returning `LEFT`, then `DOWN`;
- a first `UP` action reporting a no-op;
- a second requested `UP`.

Observed behavior:

- the first `UP` passed unchanged;
- the second `UP` was replaced with `LEFT` before execution;
- replacement count was exactly one;
- novel state removed the fallback;
- no runtime error occurred;
- the bound solver object remained available for the existing guard hook.

Runtime evidence:
`research/ARC3_AGI_BOYS_TREE_EFFECT_REPEAT_FALLBACK_RUNTIME.json`.

## Candidate validation

The deterministic candidate validator passes all checks:

- only cells `[0, 40, 41]` differ from the effect-prior parent;
- notebook, metadata, module, and fallback source hashes match the builder;
- all 48 notebook cells are preserved;
- module and activation cells compile;
- competition, tree dataset, private, GPU, and no-internet metadata are exact;
- notebook is below 1 MB;
- proxy evidence, runtime evidence, and zero-loss gates pass;
- no competition submission call exists.

Validation:
`kaggle_kernels/arc3_agi_boys_tree_effect_repeat_fallback/validation.json`.

## Claim boundary

The proxy is Qwen3-1.7B next-action accuracy, not production
Qwen3.8-Flash-Next and not hidden-game RHAE. The hard fallback can only be
promoted by a remote dev run that confirms:

1. the fallback executes at least once;
2. no incumbent full win becomes a non-win;
3. no game loses two or more completed levels;
4. no systemic startup, OOM, timeout, or shared-scorecard failure occurs.
