# ARC3 Current-State Effect Hint

Recorded: `2026-10-26T12:10:00Z`

## Evidence

Across 111 recorded game files and 11,563 actions:

- 7,709 unique observable states;
- 432 states had more than one attempted action;
- 291 states contained at least one known no-op;
- 8,367 state-action pairs;
- only one pair showed conflicting effect classes.

This supports a conservative, advisory lookup when the agent returns to an
already-seen state.

## Enhancement

Revision 16 adds a one-shot current-state action-effect hint in the user
prompt:

```text
UP -> progress (T000123)
LEFT -> known noop (T000045)
```

Rules:

- same game only;
- same whole-frame observable state and current level;
- at most three actions;
- at most 320 characters;
- success actions appear before no-ops;
- an action with conflicting success/no-op evidence is omitted;
- each state is advised at most once per playbook instance;
- wording explicitly says the hint is advisory and the model remains free to
  choose any action.

No hard action mask or refusal is introduced.

## Telemetry

- `playbook_state_effect_hint_renders`;
- `playbook_state_effect_hint_success_actions`;
- `playbook_state_effect_hint_noop_actions`;
- `playbook_state_effect_hint_conflicts_skipped`.

Stage-0 requires the schema.

## Validation

- current state with prior `UP -> progress` and `LEFT -> noop` renders both;
- the success action appears first;
- hint length stays within 320 characters;
- a second request for the same state emits nothing;
- conflict pairs are skipped and counted;
- base and Kaggle Python suites pass `506/506`.

## Kill criteria

- hint repeats every turn for the same state;
- a conflicting action is presented as certain;
- hint exceeds its char/action bounds;
- the model treats the text as a hard constraint;
- no completed-level directional gain after matched passes.

## Artifacts

Treatment:

- bytes: `655158`;
- SHA-256:
  `8e36353a80bdddfe96a92135b1476e78fbd1b104fe0ded32cab2ea4ef02f7d8b`.

Control:

- bytes: `654674`;
- SHA-256:
  `c874848dca1ed5683dff89b6c81c7c7fee95dbc54c4fbb7a84d9bc1d91b36660`.

No-op guard candidate:

- bytes: `654936`;
- SHA-256:
  `fc72ea6eacb4180ee94a1a3492cf69f55eed5c9838a4ed0784f150afff6c1255`.

## Claim boundary

This is a locally tested advisory prompt mechanism. It has no remote adoption,
RHAE gain, or hidden-score evidence.
