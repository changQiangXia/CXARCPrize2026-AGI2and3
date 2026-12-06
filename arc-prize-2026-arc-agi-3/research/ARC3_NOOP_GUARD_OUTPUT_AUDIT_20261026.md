# ARC3 No-op Guard Output Audit

Recorded: `2026-10-26T08:48:00Z`

## Purpose

Measure whether the exact-state no-op guard is actually active in a completed
run without treating a score alone as evidence.

The auditor reads the final request snapshot from each
`*_requests.jsonl` game file and reports:

- `known_noop` refusal events;
- blocked action names;
- immediately reissued blocked actions;
- refusals followed by a different action;
- refusals unresolved at the run's final snapshot;
- missing expected games and malformed request logs.

## Gate behavior

For an `agi_cache` run:

- control is audited with an expected guard value of `0`;
- treatment is audited with the explicitly requested guard value;
- if control contains a `known_noop` event, Stage-0 fails;
- if treatment guard is `1`, refusals may be zero, but the report marks the
  observed run inert so that zero activation is not misrepresented as proof;
- every observed refusal must expose a parseable blocked action;
- immediate overrides may not exceed refusals;
- missing or malformed request logs fail closed when telemetry is required.

This audit is quantitative and transcript-derived. It does not establish that
zero refusals mean there were no no-op opportunities, and it does not prove a
score gain.

## Implementation

- auditor: `src/audit_arc3_noop_guard_outputs.py`
- Stage-0 integration: `src/arc3_nonregressive_stage0_gate.py`
- tests: `tests/test_audit_arc3_noop_guard_outputs.py`

## Verification

- refusal counting: pass;
- blocked-action parsing: pass;
- immediate override detection: pass;
- redirected-action detection: pass;
- guard-disabled refusal rejection: pass;
- missing request-log rejection: pass;
- AGI cache Stage-0 guard `0/1`: pass;
- startup preflight and no-op output gate composition: pass;
- Kaggle Python suite: `497/497`;
- base Python suite: `497/497`.

No kernel was pushed and no scoring submission was made.
