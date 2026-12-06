# H73: H71 plus step-verification prompt

Registered at `2026-10-29 10:07 Asia/Shanghai`.

## Candidate

- Directory:
  `kaggle_kernels/arc3_length_stub_scoring_step_verify/`
- Kernel:
  `intoxicatinglips/arc3-memory-v3-length-stub-scoring-step-verify`
- Control: H71
  `intoxicatinglips/arc3-memory-v3-length-stub-scoring-prompt`
- Notebook SHA-256:
  `658d0c1f34d292398a3f0dc39c952a661801dc92f6ba56a643d2934a6101d1e7`
- Notebook bytes: `621,193`

H73 preserves H71 and enables the frozen harness switch:

`ARC3_STEP_VERIFICATION_HINT=1`

The already-present addendum asks the model to:

- compare actual state with predictions during multi-action plans;
- implement those checks in code;
- stop a batch when a mismatch invalidates the remaining plan;
- test uncertain interactions before committing to long batches;
- revisit the mechanics or search when no plan is found.

No external runtime, prediction grammar, model, scheduler, memory, summary, or
adaptive controller is added.

## Source evidence

Public repository:

`https://github.com/pbshgthm/arc-skill`

Pinned commit:

`aebfe39f4bcae4a5c9216fa422c3d26ee8ee31cf`

Reported public result:

- 25/25 public games and 183/183 levels under a frontier model;
- 7,627 graded predictions with 443 misses;
- single exploratory presses missed 37.1%;
- planned sequences missed 2.9%;
- 91.6% of presses were inside plans;
- batches halt at the first miss.

H73 is not a full port. It uses the local harness's existing soft prompt rule,
which is safer for the smaller target model than mandatory prediction syntax on
every action.

## Local exposure

The existing request logs confirm that this is not an inert mechanism:

- startup-hardened: `67.14%` of action-bearing turns contain multi-action plans;
- `3395/3580 = 94.83%` of paid actions occur inside batches;
- adaptive-floor: `69.20%` of action-bearing turns are multi-action;
- `3323/3501 = 94.92%` of paid actions occur inside batches;
- median multi-action batch size is `6` in both runs.

The mechanism is therefore exposed to nearly all paid actions. The unresolved
question is whether the smaller target model actually writes the expected-effect
checks.

## Validation

All 30 fail-closed checks pass:

- H71 hash unchanged;
- only title and activation cell `22` differ;
- `ARC3_STEP_VERIFICATION_HINT=1` appears once;
- scoring prompt, length retry, and dead-reasoning stub remain exact;
- summary and adaptive control remain absent;
- solved memory, harness patch, and gameplay policy spans remain exact;
- local patched `ToolAgent` rendering grows from 13,750 to 14,437 characters
  and contains the step-verification addendum exactly as expected;
- code compiles, notebook validates, metadata is private/offline/RTX/pinned
  BYOD, and no submission call or remote authorization exists.

## Matched evaluation

Control: H71.

Treatment: H73.

Plan:
`research/experiments/plans/arc3_scoring_prompt_vs_step_verify_dev_1p.json`

Launcher dry-run:

```bash
python -m src.push_arc3_matched_dev --mode length-stub-scoring-step-verify
```

Primary metric is paired mean official per-game score on `dev_default_10`.
Reject if a full win or two or more completed levels are lost, if verification
causes exploration avoidance or token inflation without action-efficiency
gain, or if traces show no actual plan-checking behavior.

## Status

Ready for a future explicit dev approval. No push, remote dev, or competition
submission exists.
