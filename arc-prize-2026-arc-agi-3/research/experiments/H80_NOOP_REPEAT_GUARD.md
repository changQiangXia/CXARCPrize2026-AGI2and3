# H80: Overridable Exact No-op Repeat Guard

Registered at `2026-10-29 11:17 Asia/Shanghai`.

## Candidate

- Directory: `kaggle_kernels/arc3_length_stub_scoring_noop_guard/`
- Kernel:
  `intoxicatinglips/arc3-memory-v3-length-stub-scoring-noop-guard`
- Control: H71
- Control SHA-256:
  `97c9e8d6cac67e4969eb32fce562bae3783684c6c3c88c0676e94904d8a85fe8`
- Candidate SHA-256:
  `bc2a442060b6ff6a717bb8e767b0e5a14c14b8529702b59c6d76876eaba054b2`
- Candidate bytes: `621,245`

Single treatment:

```text
ARC3_NOOP_REPEAT_GUARD=1
```

State identity uses the exact whole 64x64 frame. A known no-op
`(state_hash, action)` is blocked once; immediately re-issuing the same action
overrides the block. Gameplay change removes the stale verdict. A level change
clears the whole per-level store.

The inherited `ARC3_GUARDS_FROM_LEVEL=2` setting means level 1 still watches
effects but is not blocked, preserving the highest-exploration phase.

## Exposure

All 500 Tufa histories were replayed through the exact public environments:

- 500 runs, 0 replay errors;
- 68,682 executed actions;
- all-run exact no-op rate `11.44%`;
- positive-score runs: `6.06%`;
- zero-score runs: `15.79%`;
- repeated state-action rate `9.68%`;
- actionable repeated no-op state-action rate **`3.31%`**;
- actionable rate on positive runs `1.75%`;
- actionable rate on zero-score runs **`4.57%`**;
- after applying the actual level-2 and non-RESET guard scope:
  - only **387 actions (`0.56%` of all actions)** are guardable;
  - all 387 are in already-positive runs (`1.26%` of their actions);
  - zero-score runs have **zero** guardable actions because they never reach
    level 2.
- repeated state-before-action rate `16.19%`;
- return-to-seen-state rate `4.94%`.

The zero-score cohort has materially more exact no-op and cycle behavior. This
establishes exposure, not causal score gain. The guard cannot block every
exact no-op: only a repeated pair whose earlier occurrence was already known
to be a no-op. The upper-bound actionable exposure is therefore `3.31%`, not
`11.44%`.

The production guard scope is narrower still: `0.56%` overall. H80 is therefore
an action-efficiency ablation for games that already clear level 1, not a
solution for the dominant zero-score tail.

Audit:

`research/ARC3_HISTORY_CYCLE_AUDIT_20261029.md`

## Safety design

The guard is not a permanent hard block:

- a refused action can be re-issued immediately and executes;
- the verdict remains only while the exact frame is unchanged and no gameplay
  change contradicts it;
- hidden-state gated actions retain an exploration path;
- the guard is level-scoped;
- mouse coordinates are part of the action signature.

The validator executes the actual local `NoopRepeatGuard` class and confirms
all four behaviors.

## Evaluation

Plan:
`research/experiments/plans/arc3_scoring_prompt_vs_noop_guard_dev_1p.json`

Dry-run:

```bash
python -m src.push_arc3_matched_dev \
  --mode length-stub-scoring-noop-guard
```

Primary endpoint is paired official per-game score. Blocked and override
counts, actions per completed level, completed levels, full wins, tokens, and
wall clock are required diagnostics.

## Status

Locally ready but deprioritized. Do not spend a rare dev slot on H80 until
higher-completion candidates are exhausted. No push, remote dev, or
competition submission is authorized.
