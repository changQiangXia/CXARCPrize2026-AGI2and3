# ARC3 No-op Guard Replay Analysis

Recorded: `2026-10-26T09:05:00Z`

## Scope

The counterfactual replay scanned:

- 111 recorded game event files;
- 15,082 action events;
- multiple model/harness versions in `remote_outputs/`.

It computes `gameplay_changed` with the public 4-cell HUD border and then varies
only the state-identity border used by the exact-repeat guard.

| State border | No-op actions | Exact repeats | Potential blocks | Maximum overrides | Later-success conflicts |
|---:|---:|---:|---:|---:|---:|
| 0 | 477 | 1 | 1 | 0 | 0 |
| 1 | 477 | 3 | 3 | 0 | 0 |
| 2 | 477 | 6 | 6 | 0 | 0 |
| 4 | 477 | 6 | 6 | 0 | 1 |

State border `0` is the public-safe whole-frame default. Border is used to
decide whether an action changed gameplay; it is not used in the default state
identity key.

## Interpretation

- The current exact-state guard is nearly inert on our observed traces.
- Border 1 or 2 creates only a handful of candidate blocks across 111 files.
- Border 4 introduces the first later-success conflict.
- The public report of a large guard gain does not transfer as a large current
  opportunity.

## Decision

After the bounded memory enhancements, promote the whole-frame border-0 guard
as the next matched candidate over the revision-3 cache-safe treatment.

Retain:

- exact guard `0/1` as the single changed variable;
- border analysis as diagnostic evidence;
- the hardened cache-safe revision-3 treatment as the matched control;
- the immediate same-action override and level-2 minimum.

This promotion is based on the replicated public observation and the low
conflict rate, not on a local score gain. The very small local exposure remains
the main reason to treat the branch as uncertain.

The replay is not a complete-game counterfactual: blocking an action changes
the model's later trajectory, so the block counts are exposure estimates, not
score gains.

Artifacts:

- `research/ARC3_NOOP_GUARD_REPLAY_B0_20261026.json`
- `research/ARC3_NOOP_GUARD_REPLAY_B1_20261026.json`
- `research/ARC3_NOOP_GUARD_REPLAY_B2_20261026.json`
- `research/ARC3_NOOP_GUARD_REPLAY_B4_20261026.json`
