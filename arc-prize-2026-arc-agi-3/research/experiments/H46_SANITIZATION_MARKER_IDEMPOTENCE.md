# H46: Sanitization-Marker Idempotence

Registered and completed: `2026-10-26`

## Bug

`_load_sanitization` was persisted with the cleaned playbook, causing a new
backup on every later load even when the file was healthy.

## Treatment

- remove any prior marker before validation;
- attach a marker only when the current load repairs or filters data;
- keep the cleaned payload marker-free after a healthy reload.

## Verification

- first recovery creates one backup;
- second load creates no additional backup;
- second payload has no marker;
- recovered facts remain unchanged;
- base and Kaggle Python suites pass `503/503`.

## Decision

Keep as revision-11 recovery idempotence. No remote or score claim exists.
