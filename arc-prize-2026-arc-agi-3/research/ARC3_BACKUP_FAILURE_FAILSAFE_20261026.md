# ARC3 Backup-Failure Failsafe

Recorded: `2026-10-26T11:50:00Z`

## Problem

Recovery previously proceeded even if copying the original file to a backup
failed. A playbook save could then overwrite the only corrupt source, and an
event-log repair could rewrite the file without any recoverable copy.

## Enhancement

Revision 14 treats a successful pre-repair backup as a prerequisite for
destructive repair:

- playbook repair remains in memory if backup creation fails;
- all subsequent playbook saves are suppressed for that session;
- the original playbook file remains byte-for-byte untouched;
- event-log recovery returns the valid in-memory prefix;
- event-log rewrite and further appends are blocked if backup creation fails;
- recovery telemetry records blocked repair/append states.

## New telemetry

Playbook metrics:

- `playbook_load_repair_blocked`;
- `playbook_save_suppressed`.

Event-log metrics:

- `events_file_append_blocked`.

These are required by Stage-0 schema.

## Validation

- mocked backup failure leaves corrupt playbook bytes unchanged;
- later updates cannot overwrite the same playbook;
- mocked event backup failure leaves the JSONL bytes unchanged;
- subsequent event sync appends zero records;
- normal backup-success recovery behavior remains unchanged;
- base and Kaggle Python suites pass `504/504`.

## Kill criteria

- a failed backup still permits overwrite;
- an event log is rewritten or appended after failed backup;
- a later save silently clears the blocked state;
- normal backup-success recovery regresses.

## Artifacts

Treatment:

- bytes: `653466`;
- SHA-256:
  `f32fdfa324802a5eaa9a307b11e73bd9365af05e9b66a68de1f37aace16dbfe7`.

Control:

- bytes: `652982`;
- SHA-256:
  `b852ae8cf029237277118b0b0fc107b6f8e565ba3a8465294d1bdfdcfa17dd67`.

No-op guard candidate:

- bytes: `653244`;
- SHA-256:
  `d9f05dc392fd8b4afdaa9d896f536be9d6329f588f55ef5104bd3f866ec7ad53`.

## Claim boundary

This is a deterministic data-preservation fix with local tests only. It has no
remote or hidden-score evidence.
