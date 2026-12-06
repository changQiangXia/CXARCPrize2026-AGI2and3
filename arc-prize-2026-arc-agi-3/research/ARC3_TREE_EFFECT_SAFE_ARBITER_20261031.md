# ARC3 tree effect safe arbiter

Recorded:

- UTC: `2026-10-30T20:45:00Z`
- UTC+8: `2026-10-31T04:45:00+08:00`

## Decision

The quota-blocked dev remains:

- candidate: `kaggle_kernels/arc3_agi_boys_tree_system_prior`;
- kernel: `intoxicatinglips/arc3-agi-boys-tree-system-prior`;
- notebook SHA-256:
  `af3c6ed6a1c7bd500e78d29f7db64a55a0739f345a82739439d29de9a163a251`.

The new preferred local successor is:

- candidate:
  `kaggle_kernels/arc3_agi_boys_tree_effect_safe_arbiter`;
- kernel:
  `intoxicatinglips/arc3-agi-boys-tree-effect-safe-arbiter`;
- notebook SHA-256:
  `6ede3ffd7af3b8fdedd8c3787d03e94861ff56154794f2f607feee9e9ae9a1cc`;
- metadata SHA-256:
  `49771acb6a71ebd8f572095dece1aef98892c0ccbea759beabeed5d6bd825e8a`;
- module SHA-256:
  `d9b5b3752670c5e0beb99ddd127def5748e085f107a60bfeecb1a0fa6bae6e23`.

Nothing has been pushed, dev-run, or submitted for scoring.

## Mechanism

The candidate starts from the validated tiered system-message effect prior.
For a request containing exactly one primitive action, it adds two
pre-execution overrides:

1. **High-confidence arbiter**: if tree margin is at least `0.25` and the
   prompted model chose an action other than safe tree top-1, execute tree
   top-1.
2. **Repeat-no-op fallback**: if the requested action exactly repeats the
   immediately preceding action that reported no visible change, execute tree
   top-1.

The arbiter does not rewrite action batches, MOUSE actions, RESET, or novel
states. It acts at most once per analyzer turn. Missing model, malformed
state, or bridge failure fails open.

## Matched proxy result

This is a zero-generation retrospective audit over the same 180 states that
pass the production tree-margin gate `>= 0.04`.

The primary Qwen3-1.7B batch-size-1 report:

| Arm | Sample | Game macro | W/T/L vs current |
|---|---:|---:|---:|
| base | 36.67% | 38.50% | - |
| current tiered prompt | 89.44% | 79.94% | - |
| safe arbiter | **96.11%** | **92.12%** | **6/7/0** |

- game-macro delta: `+12.19pp`;
- sample delta: `+6.67pp`;
- paired game-cluster bootstrap 95%:
  `[0.02581, 0.23958]`;
- 33 overrides: 32 high-confidence and 1 repeat-no-op.

Independent matched checks:

| Check | Delta | W/T/L |
|---|---:|---:|
| generic Qwen, batch 4 | +10.72pp | 6/7/0 |
| action-advisor Qwen, batch 4 | +58.24pp | 11/2/0 |

The lower-accuracy independent checkpoint benefits more because the safe
top-1 arbiter corrects many of its off-advice choices, but directionally both
checkpoints agree and neither loses a game-level metric.

The independent v5 counterfactual tree agrees with v4's safe top-1 on every
arbiter override:

- primary batch-1: `33/33`;
- generic batch-4: `33/33`;
- action-advisor checkpoint: `160/160`.

Requiring a v4/v5 agreement gate would not change any decision in these
matched panels, so production remains on the smaller single-tree artifact.

High-margin top-1 remains strong on the independent dense Skyfall OOD sets:

- generated dense set: `197` states, top-1 `96.45%`;
- independent holdout: `21` states, top-1 `90.48%`;
- both games in the generated set retain at least `95.6%` game-level top-1.

## Sensitivity

Primary batch-size-1 threshold results:

| High-confidence margin | Game macro | W/T/L |
|---:|---:|---:|
| 0.20 | 89.56% | 5/7/1 |
| **0.25** | **92.12%** | **6/7/0** |
| 0.30 | 91.27% | 6/7/0 |
| 0.35 | 89.73% | 6/7/0 |
| 0.40 | 86.20% | 4/9/0 |

The pre-selected production threshold is `0.25`: it removes the one loss seen
at `0.20`, retains six wins, and has more upside than `0.30` or `0.35`.

## Runtime validation

The real AGI Boys `ToolAgent` class was exercised with:

- the exact tiered system-message bridge;
- a mocked tree model producing `LEFT` at margin `0.5`;
- a model request for `UP`.

Observed behavior:

- fallback candidate parsed as `LEFT`;
- requested `UP` replaced with `LEFT` before execution;
- high-confidence and total replacement counters each became one;
- novel state removed the pending fallback;
- no runtime error occurred;
- the bound solver owner remained available to existing guard hooks.

Runtime evidence:
`research/ARC3_AGI_BOYS_TREE_EFFECT_SAFE_ARBITER_RUNTIME.json`.

## Candidate validation

The deterministic validator passes:

- only cells `[0, 40, 41]` differ from the effect-prior parent;
- all 48 notebook cells are preserved;
- notebook, metadata, and module hashes match the builder;
- module and activation cells compile;
- notebook is below 1 MB;
- competition, tree dataset, private, GPU, and no-internet metadata are exact;
- primary bootstrap lower bound is positive;
- batch-4 and independent-checkpoint groups have zero losses;
- thresholds `0.25`, `0.30`, and `0.35` each have zero losses;
- actual host runtime and static checks pass;
- no competition submission call exists.

Evidence:

- `research/ARC3_TREE_EFFECT_SAFE_ARBITER_20261031.json`
- `research/experiments/plans/arc3_tree_effect_safe_arbiter_plan.json`
- `kaggle_kernels/arc3_agi_boys_tree_effect_safe_arbiter/validation.json`

The full ARC3 suite passes `719 tests, 6 subtests`.

## Claim boundary and dev gate

The proxy measures Qwen3-1.7B next-action accuracy, not production
Qwen3.8-Flash-Next and not hidden-game RHAE. Threshold `0.25` was selected
after observing this panel, so remote dev must confirm:

1. the arbiter actually executes;
2. no incumbent full win becomes a non-win;
3. no game loses two or more completed levels;
4. no systemic startup, OOM, timeout, or shared-scorecard failure occurs;
5. telemetry records both high-confidence and repeat-no-op replacement reasons.
