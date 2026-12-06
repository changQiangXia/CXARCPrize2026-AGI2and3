# ARC3 Level-Scoped Plan Invalidation

Recorded: `2026-10-26T10:20:00Z`

## Problem

The evidence playbook persisted `plan_level`, but neither level change nor
RESET inspected it. A plan written for one level could therefore remain in the
system playbook after the board changed.

Keeping `plan_level` without enforcing it was a silent state-scope bug: facts
were demoted at level boundaries, but the most action-oriented memory was not.

## Enhancement

Revision 5 adds deterministic plan invalidation:

- level change clears an active plan;
- explicit RESET clears the active plan even at the same level;
- the removed plan and its level/reason are retained for audit only;
- a one-shot active delta says the previous plan was cleared;
- the transition notice says the model should re-plan from current evidence;
- the next successful `PLAYBOOK PLAN` becomes the current plan again.

No action constraint, scheduler, model, or serving behavior is changed.

## Telemetry

Evidence-loop metrics now record:

- `playbook_plan_demotions`;
- `playbook_plan_clear_notices`.

Stage-0 requires both fields in every per-game evidence metrics file.

## Validation

- a plan written on level 1 is absent after entering level 2;
- the previous plan retains `level_changed` as its invalidation reason;
- RESET clears the current plan with reason `reset_experiment_boundary`;
- transition notices report `plan_cleared=true`;
- a cleared plan is replaced by the next explicit plan update;
- base and Kaggle Python suites pass `500/500`.

## Kill criteria

- a level-local plan survives a level change or RESET;
- plan invalidation emits more than one notice per boundary;
- a fresh plan is cleared without a new boundary;
- stable facts are affected by plan invalidation;
- no completed-level directional gain after matched passes.

## Artifacts

Treatment:

- bytes: `649902`;
- SHA-256:
  `a54791aed2113fa12a3c78759e8e4d20e43236849e5cca3d93933a1fb7ba43ad`.

Control:

- bytes: `649418`;
- SHA-256:
  `e4fcf7d3fbbedb700930661cd7c3d91be8ce4f1bb84dd267afcd074619ed4b0d`.

No-op guard candidate:

- bytes: `649680`;
- SHA-256:
  `5ca5ca4e36341edbf1f8b986d8d81dda7d41cff059fc636ca9c5427cc6a5f401`.

## Claim boundary

This is a deterministic state-scope and observability fix with local tests
only. It has no remote or hidden-score evidence.
