# ARC3 Sanitization-Marker Idempotence

Recorded: `2026-10-26T11:20:00Z`

## Problem

The load-recovery marker `_load_sanitization` was written back into the cleaned
playbook. On every later normal load, the marker made the loader believe another
sanitization event had occurred, creating another backup and recovery report.

The recovered file was safe, but the recovery path was not idempotent.

## Enhancement

Revision 11 removes any prior `_load_sanitization` marker before validating a
loaded playbook. A marker is attached only when the current load actually:

- recovers an unreadable or non-object source;
- drops malformed facts;
- downgrades evidence-less verified facts.

The cleaned payload no longer self-triggers another backup on the next process
start.

## Validation

- first malformed-load creates one backup and recovery marker;
- instantiate a second playbook from the cleaned file;
- no new backup is created;
- the second payload has no `_load_sanitization` marker;
- base and Kaggle Python suites remain `503/503`.

## Artifacts

Treatment:

- bytes: `652342`;
- SHA-256:
  `6711cb37821bc8f8fcb101aaf2f6a47efa29c62671309350e80a718f0e42c8ad`.

Control:

- bytes: `651858`;
- SHA-256:
  `c225b201cab12a75d7988516b4d26c4e89b6a0862849d1a6b82dfd70798331c7`.

No-op guard candidate:

- bytes: `652120`;
- SHA-256:
  `765cc09f735939b1e4de1b7bed54b8284371040ccb589013f93a67c6a43c0a62`.

## Claim boundary

This is a deterministic recovery-idempotence fix with local tests only. It has
no remote or hidden-score evidence.
