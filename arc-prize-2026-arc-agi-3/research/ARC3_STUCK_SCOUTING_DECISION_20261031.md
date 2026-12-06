# ARC3 stuck-state scouting decision

Recorded:

- UTC: `2026-10-31T08:20:00Z`
- UTC+8: `2026-10-31T16:20:00+08:00`
- Decision: `rejected_autonomous_scouting_override`

## Question

At repeated states or immediately after a no-op, should the runtime replace the
model's action with a deterministic scouting action?

The audit replayed public event traces through exact official-public
environments. At 3,159 trigger events, all alternative primitive controls were
counterfactually probed from the exact pre-action state.

## Upper bound

- 2,054 unique scoped states;
- 1,405 had at least one safe, visibly effective alternative (`68.4%`);
- 1,218 had a safe alternative leading to a novel visible state (`59.3%`);
- no probed action immediately completed a level;
- 0 probe errors.

This confirms that repeated/no-op states are often not true action dead ends.

## Implementable policies

Unique-state single-action results:

| Policy | States | Safe effective | Safe novel | Immediate game over | No-op/HUD |
|---|---:|---:|---:|---:|---:|
| cycle next | 1,413 | 1,323 | 684 | 11 | 79 |
| least frequent in level | 1,413 | 1,314 | 780 | 12 | 87 |
| least recent in last 12 | 1,413 | 1,314 | 804 | 11 | 88 |
| tree top-1 | 1,017 | 1,002 | 367 | 5 | 10 |
| tree top-1, margin >= .25 | 633 | 628 | 225 | 4 | 1 |

The tree high-margin arm has excellent immediate safety/effect:
`628/633 = 99.2%`, with four immediate deaths.

## Route-safety check

For unique states that exactly matched a public optimal-route state, compare
the selected policy action with the optimal next action:

| Policy | Route matches | Tested | Match rate |
|---|---:|---:|---:|
| cycle next | 45 | 270 | 16.7% |
| least frequent in level | 38 | 270 | 14.1% |
| least recent | 31 | 270 | 11.5% |
| tree top-1 | 17 | 150 | 11.3% |
| tree top-1, margin >= .25 | 9 | 86 | 10.5% |

The tree immediate-effect prior is again not route-safe. The same visible
board can hide different counters, inventories, cooldowns, or goals.

## Decision

- do not automatically replace repeated/no-op actions with any tested policy;
- do not use the tree high-margin result as a safe-arbiter promotion;
- do not create a candidate from an autonomous scouting override;
- do not request dev.

The scouting upper bound remains useful information: a model-directed probe or
explicit scouting request may be valuable when it can compare the observed
result with its current hypothesis. It is not a deterministic one-action
policy.

Artifacts:

- `src/audit_arc3_stuck_scouting_alternatives.py`
- `research/ARC3_STUCK_SCOUTING_ALTERNATIVES_20261031.json`
- `research/ARC3_STUCK_SCOUTING_ALTERNATIVES_20261031.md`
