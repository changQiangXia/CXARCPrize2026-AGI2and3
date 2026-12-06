# ARC3 Event-Log Prefix Recovery

Recorded: `2026-10-26T11:10:00Z`

## Problem

`EpisodicStore.load_events()` parsed every JSONL line without error handling.
A truncated final write or malformed line raised and could break:

- evidence-reference validation;
- playbook synchronization;
- cache-safe prompt rendering;
- post-trim effect digest generation.

The append-only event log therefore needed the same fail-open discipline as the
playbook.

## Enhancement

Revision 10 validates event lines in order and keeps only the contiguous,
index-consistent prefix:

- unreadable files are backed up and replaced by an empty event log;
- malformed JSON stops recovery at the first bad line;
- a non-object, out-of-order index, or wrong evidence ID stops recovery;
- every discarded tail line is counted;
- the original file is copied to a timestamped `.bak`;
- the cleaned prefix is atomically written before future appends;
- later `sync()` continues from the recovered prefix without ID collision.

No event from the valid prefix is deleted, and the full pre-recovery source
remains in the backup.

## Telemetry

Evidence-loop metrics now record:

- `events_file_recoveries`;
- `events_file_discarded_lines`.

Stage-0 requires the schema on every per-game evidence metrics file.

## Validation

- one valid event followed by malformed JSON recovers exactly one event;
- the backup contains the original log;
- the next sync appends `T000002`;
- recovery metadata survives into the manifest;
- base and Kaggle Python suites pass `503/503`.

## Kill criteria

- a malformed line can still abort event loading;
- a non-prefix event survives while an earlier line is discarded;
- recovered evidence IDs duplicate or skip after the next append;
- recovery deletes the original log instead of retaining a backup;
- the evidence store changes under a happy-path load.

## Artifacts

Treatment:

- bytes: `652334`;
- SHA-256:
  `d609755264ffd62abf1efaf2424ce077c8ce92c19542bcbd6a0525b7fccacf5b`.

Control:

- bytes: `651850`;
- SHA-256:
  `b59645762f6854074cddc73b377c6058cd09717356bb47cd2beeff5bbe84fc48`.

No-op guard candidate:

- bytes: `652112`;
- SHA-256:
  `a7ff20d870571fdb2a7922448657c5a6ab4ad4bab32e8d07013a31cec3a75bdd`.

## Claim boundary

This is a deterministic event-log recovery fix with local tests only. It has no
remote or hidden-score evidence.
