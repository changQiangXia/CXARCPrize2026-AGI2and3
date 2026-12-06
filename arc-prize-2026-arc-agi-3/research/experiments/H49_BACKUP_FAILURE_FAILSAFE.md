# H49: Backup-Failure Failsafe

Registered and completed: `2026-10-26`

## Rule

A successful pre-repair backup is required before any destructive repair or
subsequent append.

## Playbook behavior

If backup fails, use the sanitized state only in memory, suppress all later
playbook writes, and leave the original file untouched.

## Event-log behavior

If backup fails, return the contiguous valid prefix in memory, do not rewrite
the JSONL file, and block further appends for that store instance.

## Verification

- both source files remain byte-identical under mocked backup failure;
- later playbook updates and event syncs cannot modify them;
- blocked-repair telemetry is emitted;
- happy-path recovery remains unchanged;
- base and Kaggle Python suites pass `504/504`.

## Decision

Keep as revision-14 data-preservation policy. No remote or score claim exists.
