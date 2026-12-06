# ARC3 Reloaded-Plan Invalidation

Recorded: `2026-10-26T10:50:00Z`

## Problem

Revision 5 cleared plans when a live playbook observed a level or RESET
boundary. A different recovery path remained: if a persisted playbook was
loaded after the runtime state had already advanced from level 1 to level 2,
no boundary callback occurred during that process lifetime. The old plan could
therefore become current again on reload.

## Enhancement

Revision 8 validates the persisted plan against the store's current level
during playbook construction:

- current-level plan is retained;
- a plan from another level is cleared immediately on load;
- invalidation reason is `loaded_stale_plan`;
- a one-shot active delta requests a fresh plan;
- the playbook is persisted again in the cleared state;
- facts and configuration are otherwise unchanged.

## Validation

- write a level-1 plan;
- reload while the store current level is 2;
- confirm the plan is absent;
- confirm `previous_plan_reason=loaded_stale_plan`;
- confirm the next active delta says the prior plan was cleared;
- confirm `plan_demotions=1`;
- base and Kaggle Python suites pass `501/501`.

## Kill criteria

- a current-level plan is cleared during reload;
- a stale plan becomes current again after reload;
- more than one re-plan notice is emitted;
- normal runtime plan updates are affected by load-time validation.

## Artifacts

Treatment:

- bytes: `650362`;
- SHA-256:
  `75578bc2eaea2cb8b4fa02965dd7bf60f096ed9e9ffd733f47b83109e0f5c958`.

Control:

- bytes: `649878`;
- SHA-256:
  `96cf51b26a1f085db8ee18a0193bf1f74d2e42294b9d35bd3a6b5937bca50a55`.

No-op guard candidate:

- bytes: `650140`;
- SHA-256:
  `28fd0f8bc5ac3aac9e3e365d7395567cb78142eef86b5a53e6187dd6052ecbf8`.

## Claim boundary

This is a deterministic recovery-path fix with local tests only. It has no
remote or hidden-score evidence.
