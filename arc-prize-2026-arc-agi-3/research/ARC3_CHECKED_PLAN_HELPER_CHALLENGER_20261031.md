# ARC3 persistent checked-plan helper challenger

Recorded:

- UTC: `2026-10-30T22:05:00Z`
- UTC+8: `2026-10-31T06:05:00+08:00`

## Decision

The preferred candidate remains the safe arbiter:

- `kaggle_kernels/arc3_agi_boys_tree_effect_safe_arbiter`;
- notebook SHA-256:
  `6ede3ffd7af3b8fdedd8c3787d03e94861ff56154794f2f607feee9e9ae9a1cc`.

This challenger is shadow-only:

- candidate:
  `kaggle_kernels/arc3_agi_boys_tree_effect_safe_arbiter_checked_plan_helper`;
- kernel:
  `intoxicatinglips/arc3-agi-boys-safe-arbiter-checked-plan-helper`;
- notebook SHA-256:
  `7234c7514cb4445a311ed29dbbda46f3f9150933693d1c43e7a3f807b02eedb1`;
- metadata SHA-256:
  `1891de9d3f207c835e33ac5585675687d452301d31aa0bb46cf935cf992899b9`;
- module SHA-256:
  `9a69ea2f656a934bb71f394029cf999230e64d4f26b54694750c04d1a03e7c82`.

Exact control:
`arc3_agi_boys_tree_effect_safe_arbiter_checked_plan`.

Nothing was pushed, dev-run, or submitted for scoring.

## Single treatment

The control already enables:

`ARC3_STEP_VERIFICATION_HINT=1`

The treatment adds one persistent Python-sandbox helper:

`checked_plan(actions, expectations, observe, max_steps=64)`

Contract:

- requires one nonempty expected-feature dict per action;
- executes exactly one action at a time;
- stops before the stale suffix on refusal;
- stops on `game_over`, `level_completed`, `done`, or `run_complete`;
- compares expected scalar/list/dict fields with a caller-supplied observer;
- stops on the first mismatch;
- returns a journal plus one of `verified`, `prediction_mismatch`, `refused`, or
  a terminal status.

The helper is restored into every Python snippet through the harness's existing
persistent-function mechanism. A concise system-prompt line advertises it.
Safe-arbiter behavior, the tree model, model serving, scheduler, and game
launch remain unchanged.

## Why this is a real mechanism

Existing logs show most paid actions occur inside multi-action plans:

- `94.83%` in the startup-hardened run;
- `94.92%` in the adaptive-floor run;
- median multi-action batch size is six.

Without a stable helper, the model must repeatedly write its own prediction
comparison code. The treatment makes the check contract executable and
reusable while preserving the same sandbox action API.

## Validation

Five local CPU helper tests pass:

- verified plan executes all steps;
- mismatch stops the remaining suffix;
- refusal and terminal transitions stop before observation;
- malformed plans/contracts fail before any action;
- installation exposes the helper and prompt guidance.

The deterministic candidate validator passes:

- only cells `[0, 40, 41]` differ from the checked-plan soft-hint control;
- all 48 cells are preserved;
- safe arbiter and `ARC3_STEP_VERIFICATION_HINT=1` remain exact;
- module and activation cells compile;
- `restore_functions` retains `checked_plan` with no rejection;
- an actual `run_sandboxed_python` call restores and calls the helper, executes
  one host action, and returns `verified`;
- private/offline/GPU/competition/tree-dataset metadata is exact;
- notebook is below 1 MB;
- no competition submission call exists.

A combined runtime audit installs and initializes the tree advisor, dynamic
system prior, safe arbiter, and checked-plan helper on one real `ToolAgent`
instance in the production wrapper order. It verifies:

- all four layers install;
- the high-confidence prior changes `UP` to `LEFT`;
- a novel state removes only the dynamic prior;
- `checked_plan` guidance survives both triggered and novel prompts;
- the helper remains in retained sources after initialization;
- safe-arbiter replacement count is one and error count is zero.

Combined runtime evidence:
`research/ARC3_SAFE_ARBITER_CHECKED_PLAN_HELPER_COMBINED_RUNTIME.json`.

Evidence:

- `research/experiments/plans/arc3_checked_plan_helper_plan.json`;
- `kaggle_kernels/arc3_agi_boys_tree_effect_safe_arbiter_checked_plan_helper/validation.json`.

## Claim boundary

The helper's availability, persistence, action contract, mismatch behavior,
and fail behavior are locally verified. The model may still ignore the helper,
use weak predictions, or waste tokens on checking. Public checked-plan results
are self-reported and not an isolated AGI Boys score.

Promotion gate:

- at least `+1.0` paired mean RHAE versus the soft-hint control;
- no lost full win;
- no game loses two or more completed levels;
- telemetry or transcript must show the helper actually used.
