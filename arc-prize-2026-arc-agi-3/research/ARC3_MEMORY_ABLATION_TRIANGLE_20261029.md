# ARC3 memory ablation triangle

Recorded at `2026-10-29 10:55 Asia/Shanghai`.

## Four arms

All arms share the H71 model, scheduler, scoring prompt, length retry,
dead-reasoning stub, vision, harness patch, and startup hardening.

| Arm | Kernel suffix | Memory contents |
|---|---|---|
| H71 | `scoring-prompt` | rules + action counts + action traces + winning reasoning |
| H77 | `scoring-rule-only-memory` | rules + action counts |
| H78 | `scoring-memory-no-reasoning` | rules + action counts + action traces |
| H76 | `scoring-memory-off` | no solved-level block |

H77 changes only `ARC3_SLM_FULL_LEVELS=0`. H78 changes only
`ARC3_SLM_REASONING_CHARS=0`. H76 changes only
`ARC3_SOLVED_LEVEL_MEMORY=0`.

## Evidence before remote use

- H71 full memory appears in 441/836 recorded dev requests.
- Median full block: 5,225 characters / 1,607 surrogate tokens.
- H77-style block: 1,996 characters / 526 tokens.
- Aggregate memory-token reduction for H77: `66.35%`.
- 22 distinct blocks contain 93 rule-line instances; 87 state a concrete game
  mechanic and 6 say `not stated`.
- Corrected cross-level transfer over 45 adjacent transitions:
  - previous last-30 trace matches the next first action `17.78%`;
  - random action-distribution baseline is `14.35%`;
  - first-30 positional match is `14.56%`.
- The previous older-base memory-on/off Stage-0 had memory-on `44.716`, off
  `48.238`, W/L/T `2/4/4`, but its panel gate failed and the interval crossed
  zero.

The ordered action trace therefore adds little cross-level signal. Action-set
overlap is high mainly because games repeatedly use the same small set of
controls.

## Recommended experiment order

### Round 1: H71 control vs H77

Batch:

- control H71;
- treatment H77.

This is the highest-information first test because it preserves the useful,
compact rules while removing the two suspected anchoring channels.

Decision:

- **H77 clearly wins:** keep H77 as the low-risk memory policy. Do not spend
  the next dev round on H76 unless a full attribution triangle is still worth
  the compute.
- **H77 ties with lower tokens/actions:** keep H77 only if completed levels
  and incumbent full wins do not regress.
- **H77 loses:** test H78 next. If H78 recovers, the successful action trace
  is useful; if H78 also loses, winning reasoning is useful.
- **H77/H71 inconclusive:** run H78 to isolate reasoning removal, then H76 as
  the opposite endpoint if the memory block still has no detectable effect.

### Round 2: H71 control vs H76

Reuse H71 as the control. H76 answers whether solved-level memory as a whole
helps on the current H71 base.

- **H76 wins:** remove memory before testing prompt stacks.
- **H76 loses:** retain memory; use H77 evidence to tune what it contains.
- **Ineffective/inconclusive:** keep full memory as the conservative default
  unless H77 already established a token/level-safe win.

### Alternative Round 2: H71 control vs H78

Use when H77 loses or is inconclusive. H78 keeps the full action trace and
removes only reasoning. A positive H78 result means the reasoning tail was the
stale component; a negative result means the action trace and/or rules are
needed.

## What not to do

- Do not run H76 versus H77 without an H71 anchor; that would not tell whether
  both lost to the incumbent.
- Do not combine either memory variant with H73, H74, H72, or H75 before the
  memory branch has a safety result.
- Do not interpret lower block tokens as a score gain. Context cost is only a
  supporting endpoint.
- Do not promote based on one aggregate mean. Retain per-game wins/losses,
  completed levels, full wins, context trims, and fatal failures.

## Deferred finalist

H79 combines H77 rule-only memory with H73 plan verification and H74 automatic
frame diff. It remains `ready_for_dev_request=false` until all three
components pass independently:

`research/experiments/H79_RULE_ONLY_ACTION_LOOP.md`

## Separate cycle-control arm

H80 is not part of the memory triangle. It enables the existing exact
whole-frame no-op state-action guard on H71:

`research/experiments/H80_NOOP_REPEAT_GUARD.md`

The replayed 500-run corpus contains `11.44%` exact no-ops overall, rising to
`15.79%` on zero-score runs. H80 can be tested independently against H71.

## Candidate records

- `research/experiments/H71_LENGTH_STUB_SCORING_PROMPT.md`
- `research/experiments/H77_RULE_ONLY_MEMORY.md`
- `research/experiments/H78_MEMORY_NO_REASONING.md`
- `research/experiments/H79_RULE_ONLY_ACTION_LOOP.md`
- `research/experiments/H80_NOOP_REPEAT_GUARD.md`
- `research/experiments/H76_SCORING_PROMPT_MEMORY_OFF.md`
- `research/ARC3_SOLVED_MEMORY_EXPOSURE_20261029.md`
- `research/ARC3_OVERNIGHT_CANDIDATE_MATRIX_20261029.json`

No remote dev, push, or scoring is authorized by this document.
