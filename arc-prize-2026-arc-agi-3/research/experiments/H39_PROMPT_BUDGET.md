# H39: Plan-First Prompt Budget

Registered and completed: `2026-10-26`

## Bug reproduction

Six verified facts with long claims and multiple evidence IDs, plus one plan,
were rendered under a 900-character cap. The old assembler emitted the plan
last and truncated it away.

## Treatment

- emit the plan immediately after fixed instructions;
- preserve footer and configured size;
- rank facts highest-first;
- show at most three evidence IDs per fact with an omitted count;
- emit only facts that fit the remaining shared budget;
- add the effect digest only if space remains.

## Verification

- reproducer now retains the exact critical plan;
- footer remains present;
- output length stays within the configured cap;
- dropped fact lines and omitted evidence refs are counted;
- replacement no-op-guard branch remains a single profile switch;
- base and Kaggle Python suites pass `500/500`.

## Decision

Keep as revision-4 prompt-integrity behavior. No remote or score claim exists.
