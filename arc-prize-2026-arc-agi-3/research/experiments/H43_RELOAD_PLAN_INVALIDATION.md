# H43: Reloaded-Plan Invalidation

Registered and completed: `2026-10-26`

## Bug

A plan created on level 1 could be restored after the process restarted on
level 2 because no boundary callback fired during the new process lifetime.

## Treatment

At playbook construction, compare `plan_level` with the store's current level.
Clear a mismatched plan with reason `loaded_stale_plan` and persist the cleared
state.

## Verification

- level-1 plan + level-2 reload clears the plan;
- previous plan metadata and one-shot delta are present;
- `plan_demotions=1`;
- same-level reload behavior is unchanged;
- base and Kaggle Python suites pass `501/501`.

## Decision

Keep as revision-8 recovery safety. No remote or score claim exists.
