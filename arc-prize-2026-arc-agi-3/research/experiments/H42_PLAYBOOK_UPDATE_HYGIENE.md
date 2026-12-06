# H42: Playbook Update Hygiene

Registered and completed: `2026-10-26`

## Treatment

- normalize claim whitespace;
- deduplicate active claims case-insensitively within scope;
- normalize and deduplicate evidence IDs;
- reject empty claims defensively;
- make repeated RETRACT idempotent in accepted/redundant accounting.

## Verification

- differently cased claims merge into one reinforced fact;
- duplicate evidence IDs collapse to one;
- second retraction returns `accepted=0`, `redundant=1`;
- statistics match returned update counts;
- base and Kaggle Python suites pass `500/500`.

## Decision

Keep as revision-7 update hygiene. No remote or score claim exists.
