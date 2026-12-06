# ARC3 safe-arbiter checked-plan challenger

Recorded:

- UTC: `2026-10-30T21:20:00Z`
- UTC+8: `2026-10-31T05:20:00+08:00`

## Decision

The preferred candidate remains:

- `kaggle_kernels/arc3_agi_boys_tree_effect_safe_arbiter`;
- notebook SHA-256:
  `6ede3ffd7af3b8fdedd8c3787d03e94861ff56154794f2f607feee9e9ae9a1cc`.

The quota-blocked dev remains:

- `kaggle_kernels/arc3_agi_boys_tree_system_prior`;
- notebook SHA-256:
  `af3c6ed6a1c7bd500e78d29f7db64a55a0739f345a82739439d29de9a163a251`.

This turn adds one shadow challenger for a future matched dev pair:

- candidate:
  `kaggle_kernels/arc3_agi_boys_tree_effect_safe_arbiter_checked_plan`;
- kernel:
  `intoxicatinglips/arc3-agi-boys-tree-effect-safe-arbiter-checked-plan`;
- notebook SHA-256:
  `99d9c80d62b545d14831e3d759e205a7812c12b8f60dae36806658d43d302bc9`;
- metadata SHA-256:
  `00cec6d779f9658db0edfa8e5ce4b82f96ced63a17b0570ef724645653e1cca0`.

It is not promoted above the safe arbiter. Nothing was pushed, dev-run, or
submitted for scoring.

## Single treatment

The challenger changes only:

`ARC3_STEP_VERIFICATION_HINT=1`

The frozen harness then adds its existing soft guidance:

- compare predicted and observed state during a multi-action plan;
- implement those checks in code;
- stop a batch when a mismatch invalidates the remaining plan;
- test uncertain interactions before committing to a long batch.

No model, scheduler, memory, tree model, safe-arbiter threshold, action
executor, guard, or competition launcher is changed.

## Source evidence

Public source:

- `pbshgthm/arc-skill`, commit
  `aebfe39f4bcae4a5c9216fa422c3d26ee8ee31cf`;
- reported 25/25 public games and 183/183 levels under a frontier model;
- 7,627 graded predictions with 443 misses;
- single exploratory presses missed `37.1%`;
- planned sequences missed `2.9%`;
- `91.6%` of presses were inside plans;
- batches halt on the first prediction mismatch.

Recent public notebook:

- `evgendvorkin/arc-3-checkedplan-sc25-47-6-tu93-22-2`;
- last public run `2026-10-30T13:13:02Z`;
- self-reported local result: `49.36%` over 10 games;
- self-reported sc25 `27.40% -> 47.62%` and tu93
  `17.05% -> 22.22%`;
- the notebook states that historical runs used different Duck versions and
  did not isolate the checked-plan contribution.

This evidence is graded as public self-report, not an independent matched
result on the AGI Boys lineage.

## Why this challenger is exposed

Existing request logs show that the target agent makes heavy use of planned
batches:

- `67.14%` of action-bearing turns in the startup-hardened run contain
  multi-action plans;
- `3,395 / 3,580 = 94.83%` of paid actions occur inside batches;
- adaptive-floor exposure is `69.20%` of turns and
  `3,323 / 3,501 = 94.92%` of actions;
- median multi-action batch size is six in both runs.

The soft hint is therefore not inert with respect to the dominant action
pattern. Whether the larger Flash-Next model actually writes the requested
checks remains the critical unknown.

## Validation

The deterministic candidate validator passes:

- only cells `[0, 5]` differ from the validated safe-arbiter parent;
- all 48 cells are preserved;
- `ARC3_STEP_VERIFICATION_HINT=1` appears exactly once;
- the safe arbiter remains present;
- private, offline, GPU, competition, and tree-dataset metadata are exact;
- notebook is below 1 MB;
- no competition submission call exists;
- rendering the real AGI Boys prompt with the switch disabled omits the
  addendum;
- rendering with the switch enabled contains the addendum.

Validation:

`kaggle_kernels/arc3_agi_boys_tree_effect_safe_arbiter_checked_plan/validation.json`.

The existing step-verification runtime tests also pass (`2 passed`).

## Future matched-dev gate

If the user approves a second dev lane after quota refresh, the clean A/B is:

- control: `arc3_agi_boys_tree_effect_safe_arbiter`;
- treatment:
  `arc3_agi_boys_tree_effect_safe_arbiter_checked_plan`;
- one pass per arm;
- no scoring.

Promote only if the treatment improves paired mean RHAE by at least `1.0`
point, preserves every full win, and no game loses two or more completed
levels. Otherwise retain the safe arbiter.
