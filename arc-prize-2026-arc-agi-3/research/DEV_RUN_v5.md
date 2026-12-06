# ARC-AGI-3 v5 Development Run

Status: complete - promoted to confirmation

## Purpose

Test one-shot stagnation re-grounding after the v4 batch limiter proved inert
on a single-action trajectory.

## Configuration

- Private kernel: `intoxicatinglips/arc3-duck-d-prime-candidate`
- Version: 5
- Game: `wa30`
- Runtime: 20 minutes after server readiness
- Non-submission, internet disabled
- Batch limiter: disabled
- Re-grounding: enabled from level 2
- Reports: 120 actions/80k tokens, then 180 actions/160k tokens
- Maximum reports per level: 2

## Results

- Server ready after 880 seconds.
- `wa30`: RHAE `4.26`, 2/9 levels, 273 actions, 133,631 tokens.
- v4 control: RHAE `2.22`, 1/9 levels.
- The re-grounding guard fired once at the hard threshold after 181 total
  actions. It refused the attempted action with zero environment actions spent.
- The model explicitly re-grounded, inspected the frame, named its hypothesis,
  and later completed level 2.
- The soft threshold was not observed because multiple action calls inside one
  Python snippet were not included in the guard count until snippet exit.

## Decision

- The one-run result clears the pre-registered MDE (`+2.04`).
- Do not promote to the final candidate from one run.
- Confirm with v6 after fixing same-snippet action counting.
