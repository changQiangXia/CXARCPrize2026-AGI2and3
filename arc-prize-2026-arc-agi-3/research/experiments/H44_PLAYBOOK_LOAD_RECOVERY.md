# H44: Playbook Load Recovery

Registered and completed: `2026-10-26`

## Treatment

- back up corrupt or non-object playbook sources;
- recover to an empty safe playbook when JSON parsing fails;
- filter malformed/duplicate facts;
- normalize evidence and numeric fields;
- downgrade evidence-less verified facts to assumed;
- force `next_id` above all recovered fact IDs.

## Verification

- malformed JSON produces a backup and empty safe playbook;
- valid/invalid mixed data retains only the safe fact;
- invalid level facts remain inactive;
- recovery telemetry reports dropped and downgraded counts;
- base and Kaggle Python suites pass `502/502`.

## Decision

Keep as revision-9 fail-open recovery behavior. No remote or score claim exists.
