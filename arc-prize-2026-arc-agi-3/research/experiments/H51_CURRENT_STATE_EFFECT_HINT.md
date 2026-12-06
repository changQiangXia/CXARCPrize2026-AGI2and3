# H51: Current-State Effect Hint

Registered and completed: `2026-10-26`

## Hypothesis

When the agent revisits an observable state, a bounded reminder of actions that
previously produced progress or no effect can reduce redundant exploration.

## Treatment

- same game, state, and level only;
- up to three actions;
- up to 320 characters;
- success before no-op;
- conflicting action evidence omitted;
- one emission per state;
- advisory wording only.

## Verification

- progress/no-op actions render with evidence IDs;
- success priority is deterministic;
- conflicting evidence is skipped and counted;
- repeated calls for the same state are empty;
- base and Kaggle Python suites pass `506/506`.

## Decision

Keep as revision-16 advisory behavior. No remote or score claim exists.
