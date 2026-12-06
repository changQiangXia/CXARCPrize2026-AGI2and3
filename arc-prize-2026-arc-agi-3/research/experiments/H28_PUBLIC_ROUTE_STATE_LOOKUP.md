# H28: Exact Public-Route State Lookup

Recorded:

- UTC: `2026-10-25T06:25:00Z`
- UTC+8: `2026-10-25T14:25:00+08:00`

## Hypothesis

An exact full-frame state hash dictionary built from the 25 official public
optimal routes can recover verified next actions with no action errors and
without any ambiguous override.

This experiment tests route reconstruction and parser parity, not hidden
generalization.

## Result

- 25 routes;
- 5,502 route transitions;
- 5,496 unique hashes;
- 5,494 unique, unambiguous action states;
- 2 ambiguous hashes excluded;
- control counterfactual checkpoints: `546/546` correct;
- click counterfactual checkpoints: `439/439` correct;
- wrong actions: `0`;
- index size: 257,364 bytes.

## Decision

Keep as a local public-route oracle. Do not embed it as a hidden-score
mechanism.

The rules audit says the 25 official public environments are development
resources, while leaderboard games are hidden. Public exact-state coverage is
therefore strong validation evidence and zero direct hidden-score evidence.

Artifacts:

- `research/ARC3_PUBLIC_ROUTE_STATE_INDEX.json`
- `research/ARC3_PUBLIC_ROUTE_ORACLE_20261025.md`
- `src/build_arc3_public_route_state_index.py`
