# ARC-AGI-3 v6 Confirmation Run

Status: complete - confirmation failed

## Purpose

Confirm the v5 stagnation re-grounding gain after fixing action counting inside
a Python snippet that executes several single-action calls.

## Configuration

- Private kernel: `intoxicatinglips/arc3-duck-d-prime-candidate`
- Version: 6
- Game: `wa30`
- Runtime: 20 minutes after server readiness
- Non-submission, internet disabled
- Batch limiter: disabled
- Re-grounding: enabled from level 2
- First report: 120 actions or 80k tokens without progress
- Second report: after a 60-action/40k-token cooldown
- Maximum reports per level: 2

## Expected change

The same-snippet executed action count is now included, so re-grounding should
fire at the soft threshold near 120 actions since the last level transition,
not only at the stale hard threshold.

## Results

- Server ready after 979 seconds.
- `wa30`: RHAE `2.22`, 1/9 levels, 220 actions, 158,684 tokens.
- Re-grounding fired once at the soft threshold after 50 actions and 80,499
  tokens; zero environment actions were spent.
- `ft09`: 6/6 levels, RHAE `100.00`, 96 actions, 73,477 tokens.
- Two-game mean RHAE was `51.11`, but the primary `wa30` metric failed to
  reproduce v5.

## Decision

- Do not promote either stagnation intervention.
- Disable both batch shortening and re-grounding in the candidate default.
- The `ft09` full win is encouraging but belongs to a different game and is not
  evidence for a `wa30` post-processing gain.
