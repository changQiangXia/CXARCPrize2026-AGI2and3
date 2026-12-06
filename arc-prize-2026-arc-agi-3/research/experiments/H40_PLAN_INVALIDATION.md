# H40: Level-Scoped Plan Invalidation

Registered and completed: `2026-10-26`

## Bug

The playbook stored `plan_level` but did not consult it at level or RESET
boundaries. An obsolete action plan could therefore survive into a new puzzle.

## Treatment

- clear active plan on level change;
- clear active plan on explicit RESET;
- preserve the old plan only as audit metadata;
- emit one re-plan notice through active delta and transition telemetry;
- set the next `PLAYBOOK PLAN` as current.

## Verification

- level transition test confirms the old plan is removed;
- RESET test confirms same-level plan invalidation;
- transition detail includes `plan_cleared=true`;
- renderer shows stale-plan status until a new plan is written;
- base and Kaggle Python suites pass `500/500`.

## Decision

Keep as revision-5 state-scope behavior. No remote or score claim exists.
