# ARC3 Nonfatal Playbook Save Errors

Recorded: `2026-10-26T12:00:00Z`

## Problem

`save_playbook()` runs from plan updates, level transitions, RESET handling,
and load recovery. An atomic write failure could raise into the action path and
terminate the current turn even though the in-memory playbook remained valid.

## Enhancement

Revision 15 makes cache-safe playbook persistence fail-open:

- save exceptions are caught;
- `playbook_save_errors` is incremented;
- in-memory facts and plan remain available;
- the failure is logged without changing its meaning to successful persistence;
- the next update retries the write;
- a later successful save persists the full accumulated state.

The pre-existing rule remains: repair without a successful backup is still
suppressed and cannot be overwritten by a retry.

## Stage-0

Every evidence metrics file must include `playbook_save_errors`.
A nonzero value is observability, not an automatic run failure, because the
in-memory action loop can continue and a later save may recover.

## Validation

- mocked `OSError` leaves the update accepted in memory;
- no playbook file is created by the failed save;
- `playbook_save_errors=1`;
- the next update retries successfully;
- both facts persist after retry;
- base and Kaggle Python suites pass `505/505`.

## Artifacts

Treatment:

- bytes: `653562`;
- SHA-256:
  `1a5e28ad3d6eb60e7757e41818493e062b6fbcbed722994f60d1b6fd0c23bfe8`.

Control:

- bytes: `653078`;
- SHA-256:
  `a37fb2682c8d91b943bd3b3fcbee0ffbce87edd2c0b66fc6e0c670b6518b871b`.

No-op guard candidate:

- bytes: `653340`;
- SHA-256:
  `f02b3c39a844d7903678c222a0934e3b127d7ba5f7d1941a9443289a07bded94`.

## Claim boundary

This is a deterministic persistence-fail-open fix with local tests only. It has
no remote or hidden-score evidence.
