# H45: Event-Log Prefix Recovery

Registered and completed: `2026-10-26`

## Bug

A single malformed JSONL event line raised during `load_events()`, potentially
breaking evidence validation, playbook rendering, and effect digests.

## Treatment

- parse lines in order;
- stop at the first malformed or non-contiguous event;
- back up the original JSONL file;
- atomically rewrite only the valid prefix;
- preserve the recovery metadata in subsequent manifests;
- continue append IDs from the recovered prefix.

## Verification

- one valid event plus malformed tail recovers one event;
- next sync appends `T000002` without collision;
- discarded-line count and backup path are recorded;
- happy-path behavior is unchanged;
- base and Kaggle Python suites pass `503/503`.

## Decision

Keep as revision-10 fail-open event recovery. No remote or score claim exists.
