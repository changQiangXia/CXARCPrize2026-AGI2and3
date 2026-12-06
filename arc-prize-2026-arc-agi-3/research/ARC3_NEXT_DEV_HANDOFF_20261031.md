# ARC3 next dev handoff

Recorded:

- UTC: `2026-10-30T22:50:00Z`
- UTC+8: `2026-10-31T06:50:00+08:00`

## Fixed identities

The user-reported dev blocked by platform time quota remains:

- candidate: `kaggle_kernels/arc3_agi_boys_tree_system_prior`;
- kernel: `intoxicatinglips/arc3-agi-boys-tree-system-prior`;
- notebook SHA-256:
  `af3c6ed6a1c7bd500e78d29f7db64a55a0739f345a82739439d29de9a163a251`.

This is not the same kernel as `arc3-qwen-action-advisor`.

## First choice after quota refresh

Status at `2026-10-31T02:37:14Z`: versions `1` and `2` were canceled while
queued; version `3` was re-pushed and is initially
`KernelWorkerStatus.RUNNING`; no scoring submission.

If no stronger candidate appears before the user's refresh notice, run one dev
pass for:

- candidate:
  `kaggle_kernels/arc3_agi_boys_tree_effect_safe_arbiter`;
- kernel:
  `intoxicatinglips/arc3-agi-boys-tree-effect-safe-arbiter`;
- notebook SHA-256:
  `6ede3ffd7af3b8fdedd8c3787d03e94861ff56154794f2f607feee9e9ae9a1cc`;
- metadata SHA-256:
  `49771acb6a71ebd8f572095dece1aef98892c0ccbea759beabeed5d6bd825e8a`;
- output: `submission.parquet`;
- passes: `1`;
- scoring: not authorized as part of the dev action.

Purpose:

- verify the dynamic tree system prompt;
- verify safe-arbiter telemetry;
- measure full-game RHAE and level completion;
- check for lost full wins, two-level regressions, startup failure, OOM, or
  timeout.

Validation:

- `kaggle_kernels/arc3_agi_boys_tree_effect_safe_arbiter/validation.json`;
- full ARC3 suite `719 passed, 6 subtests passed`;
- actual AGI Boys `ToolAgent` runtime audit passed;
- no Kaggle action has been taken.

## Optional second matched-dev lane

The preferred next-lane treatment is now:

- control:
  `intoxicatinglips/arc3-agi-boys-tree-effect-safe-arbiter`;
- treatment:
  `intoxicatinglips/arc3-agi-boys-safe-arbiter-dynamic-checked-plan`;
- treatment notebook SHA-256:
  `8c6ce466f01645c65060e857fcdd9ef815392a1a055d9c8bcc5181e0fcc4baf7`;
- one pass per arm;
- no scoring.

It adds the persistent `checked_plan` helper but exposes its guidance only on
tree-trigger turns. This replaces the earlier global-soft-hint treatment as
the preferred second lane.

If two dev kernels are permitted and runtime remains available:

- legacy control:
  `intoxicatinglips/arc3-agi-boys-tree-effect-safe-arbiter`;
- legacy treatment:
  `intoxicatinglips/arc3-agi-boys-tree-effect-safe-arbiter-checked-plan`;
- treatment notebook SHA-256:
  `99d9c80d62b545d14831e3d759e205a7812c12b8f60dae36806658d43d302bc9`;
- one pass per arm;
- no scoring.

The treatment changes only `ARC3_STEP_VERIFICATION_HINT=1`.

Promotion rule:

- keep only if the model shows plan-checking behavior in transcripts;
- do not attribute a small mean difference to the treatment without checking
  full wins and per-game level losses;
- retain safe-arbiter if the result is noisy or inconclusive.

## Lower-priority helper lane

The persistent helper treatment is:

- control:
  `intoxicatinglips/arc3-agi-boys-tree-effect-safe-arbiter-checked-plan`;
- treatment:
  `intoxicatinglips/arc3-agi-boys-safe-arbiter-checked-plan-helper`;
- treatment notebook SHA-256:
  `7234c7514cb4445a311ed29dbbda46f3f9150933693d1c43e7a3f807b02eedb1`;
- one pass per arm;
- no scoring.

Promotion additionally requires transcript evidence that `checked_plan` was
actually invoked at informative moments. Its existence in the sandbox is not
enough.

## Dev acceptance

Integration must pass before score interpretation:

- kernel reaches `COMPLETE`;
- `submission.parquet` exists;
- the model server starts and all scheduled games start;
- safe-arbiter status file exists;
- at least one of the tree prompt or arbiter counters is nonzero when a trigger
  occurs;
- no shared-scorecard/startup failure.

Regression gate:

- no incumbent full win becomes a non-win;
- no game loses two or more completed levels;
- no systemic OOM/timeout/startup failure.

Score gate:

- one-pass mean score alone is insufficient when it differs by only a few
  points;
- use game-level wins/ties/losses and known same-code variance before deciding
  whether a treatment is genuinely better.

## Approval sentence

The exact first action should not start until the user explicitly approves:

`批准 ARC3 safe-arbiter 首推 dev，1 pass，不提交 scoring`

For the optional matched pair, require a separate exact approval naming both
kernels and both single-pass arms.
