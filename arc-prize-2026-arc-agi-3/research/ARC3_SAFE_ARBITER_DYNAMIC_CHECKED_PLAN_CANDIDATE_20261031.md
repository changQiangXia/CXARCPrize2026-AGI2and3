# ARC3 safe-arbiter dynamic checked-plan candidate

Recorded:

- UTC: `2026-10-31T02:55:00Z`
- UTC+8: `2026-10-31T10:55:00+08:00`

## Role

This is the next candidate prepared for a possible dev run. It has not been
pushed or scored.

Exact control:

`kaggle_kernels/arc3_agi_boys_tree_effect_safe_arbiter`

Candidate:

- `kaggle_kernels/arc3_agi_boys_tree_effect_safe_arbiter_dynamic_checked_plan`;
- kernel:
  `intoxicatinglips/arc3-agi-boys-safe-arbiter-dynamic-checked-plan`;
- notebook SHA-256:
  `8c6ce466f01645c65060e857fcdd9ef815392a1a055d9c8bcc5181e0fcc4baf7`;
- metadata SHA-256:
  `eeab29a0a969e04ebf21648313be67bdf525fd3f182bba9ca0922be3a6c5f12c`;
- module SHA-256:
  `7a37b07b0f68f4dcaaa00b045a02a74f5e2e5d77a7d295db34a4f0d6832f284a`.

## Single treatment

The candidate retains the exact safe-arbiter candidate and adds:

1. a persistent sandbox function
   `checked_plan(actions, expectations, observe, max_steps=64)`;
2. one short system-prompt instruction describing the helper, but only on
   turns where the tree advisor has triggered.

The helper:

- executes exactly one action at a time;
- stops before a stale suffix on refusal;
- stops on terminal transition;
- compares caller-supplied expected fields with an observer;
- returns `verified`, `prediction_mismatch`, `refused`, or a terminal status.

The guidance is removed from the system prompt on novel/non-trigger turns. No
global `ARC3_STEP_VERIFICATION_HINT` is enabled.

Cost audit:

- helper guidance is `284` characters, roughly `71` tokens;
- helper source is `1,988` characters and stays in the Python sandbox, not the
  model prompt;
- observed trigger exposure at margin `0.04` was `14` actions in advisor v7
  and `22` in advisor v8;
- approximate guidance overhead was `994` and `1,562` tokens respectively;
- even if all ten games exhausted the six-call advisor cap, the rough upper
  bound is about `4,260` prompt tokens per ten-game run.

Evidence:
`research/ARC3_DYNAMIC_CHECKED_PLAN_COST_AUDIT_20261031.json`.

## Why this variant

It addresses the public-discussion warning that auxiliary tools are often
ignored while still avoiding a permanent prompt/token tax:

- the base prompt remains unchanged on ordinary turns;
- guidance appears exactly when the tree model has identified a stall/no-op
  or visual-repeat condition;
- the same turn already changes the system prior, so this does not add a new
  cache-divergence event;
- the helper contract is deterministic and locally executable.

## Local verification

Four new dynamic-helper tests pass:

- no guidance on ordinary prompts;
- guidance appears for short and long tree-trigger prompts;
- guidance is removed when returning to a novel state;
- the helper remains in retained sources.

The real `ToolAgent` runtime audit verifies, on one instance:

- tree advisor, safe arbiter, and dynamic helper all install;
- ordinary prompt excludes the helper guidance;
- triggered prompt includes both the tree prior and helper guidance;
- novel prompt clears both prior and guidance;
- `UP` is replaced by safe top-1 `LEFT`;
- safe-arbiter replacement count is one and errors are zero;
- `checked_plan` remains in retained sources.

The real `run_sandboxed_python` test restores `checked_plan`, executes one host
action, and returns `verified`.

Evidence:

- `research/ARC3_SAFE_ARBITER_DYNAMIC_CHECKED_PLAN_RUNTIME.json`;
- `kaggle_kernels/arc3_agi_boys_tree_effect_safe_arbiter_dynamic_checked_plan/validation.json`;
- full ARC3 suite `719 passed, 6 subtests passed`.

## Dev gate

If approved, use:

- control:
  `intoxicatinglips/arc3-agi-boys-tree-effect-safe-arbiter`;
- treatment:
  `intoxicatinglips/arc3-agi-boys-safe-arbiter-dynamic-checked-plan`;
- one pass each;
- no scoring.

Promotion requires:

- transcript evidence that `checked_plan` was called;
- at least `+1.0` paired mean RHAE versus control;
- no lost full win;
- no game losing two or more completed levels;
- no startup/OOM/timeout/shared-scorecard failure.

Approval sentence:

`批准 ARC3 safe-arbiter vs dynamic-checked-plan matched dev，各 1 pass，不提交 scoring`
