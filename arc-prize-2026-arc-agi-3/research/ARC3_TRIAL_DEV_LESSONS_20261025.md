# ARC3 Trial Dev Lessons

Recorded:

- UTC: `2026-10-25T14:30:00Z`
- UTC+8: `2026-10-25T22:30:00+08:00`

## Scope

The `ARC3 Score-First Deterministic Composite` dev run was an exploratory
trial only.

It was not:

- a nonregressive candidate run;
- a defense against degradation;
- an optimization of the nonregressive candidate;
- matched against a same-source v3 control.

Its numbers are therefore not used as candidate promotion evidence.

## What the trial exposed

1. `KernelWorkerStatus.COMPLETE` does not mean every game completed cleanly.
2. Multiple game threads shared one runtime status temporary filename.
3. A failed `tmp -> final` replace crashed two games.
4. Episodic pre-sync/playbook writes had the same atomic-write risk.
5. Aggregate benchmark output can still contain scores for crashed games.
6. The existing record ingestion treated only timeout as invalid; `crashed`
   could remain a valid record.

## Lessons adopted by the candidate

- Per-path locks and process/thread-unique temporary filenames for runtime and
  episodic JSON writes.
- Runtime status persistence is telemetry-only; `OSError` is logged and the
  model action path continues.
- Intentional `ProbeConstraintError` remains fail-closed.
- Concurrent-write and simulated-disk-failure regression tests.
- `crashed`, `error`, `failed`, and `exception` terminal states are invalid
  records in the evaluation layer.
- Stage-0 has an explicit `all_game_states_clean` hard gate.
- Worker completion, nonempty benchmark, and positive aggregate score are not
  sufficient evidence of a valid run.

## Required run acceptance

A run is eligible for paired analysis only if:

- the worker is complete;
- every selected record is valid;
- no game state contains a crash/error marker;
- profile and circuit-breaker status match the arm;
- stage-specific telemetry is present;
- the local gate report passes.

## Claim boundary

This document records incident-derived engineering requirements. It does not
establish score improvement or score non-inferiority.
