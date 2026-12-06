# ARC3 Exact Public-Route State Oracle

Recorded:

- UTC: `2026-10-25T06:25:00Z`
- UTC+8: `2026-10-25T14:25:00+08:00`

## Result

The CC-BY-4.0 25-game optimal-route dataset was replayed through the exact
public engines. Every settled frame except a terminal frame was indexed as:

```text
full visible-state hash -> verified next action
```

| Item | Value |
|---|---:|
| Games | 25 |
| Route transitions | 5,502 |
| Unique state hashes | 5,496 |
| Unique, non-ambiguous action states | 5,494 |
| Ambiguous state hashes | 2 |
| Index size | 257,364 bytes |

Ambiguous hashes are excluded rather than guessed.

Checkpoint validation:

| Dataset | Exact lookup | Correct | Miss | Wrong |
|---|---:|---:|---:|---:|
| control counterfactuals | `546` | `546` | `0` | `0` |
| click counterfactuals | `439` | `439` | `0` | `0` |

## Scoring boundary

This is **not a hidden-score candidate**. The competition rules state that the
25 official public environments are development resources; the leaderboard
uses hidden games. An exact public-state dictionary can reconstruct local
public routes and validate parsing/action coordinates, but it cannot by itself
raise hidden RHAE.

Do not embed the route index into the final candidate merely because its public
lookup rate is 100%. Doing so would confuse a development oracle with hidden
generalization.

## Appropriate uses

- exact engine/action-coordinate regression tests;
- validating observed-state hashing;
- replaying public routes through candidate controllers;
- measuring when an exploratory policy returns to a known successful route;
- building local hard-tail and post-processing audits.

Artifacts:

- `research/ARC3_PUBLIC_ROUTE_STATE_INDEX.json`
- `src/build_arc3_public_route_state_index.py`
