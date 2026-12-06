# ARC3 Model Activity Gate

Recorded: `2026-10-26T08:52:00Z`

## Purpose

Reject a kernel that reports `COMPLETE` but never reaches a usable model
runtime. This directly covers the prior v3 failure where the benchmark issued
only a warmup RESET while SGLang remained in `loading`.

## Required evidence

For each `agi_cache` arm:

- `/kaggle/working/server_health.json` exists;
- `ready=true`;
- `phase="ready"`;
- startup `elapsed_seconds > 0`;
- a malformed, missing, or timeout health file fails Stage-0.

Across the matched pair:

- total generated tokens must be greater than zero;
- total actions must exceed one warmup action per game record.

These checks supplement the per-game evidence and no-op telemetry. A zero-token
or warmup-only run cannot pass even if Kaggle marks the kernel complete.

## Implementation

- `server_health_checks()` and `model_activity_checks()` in
  `src/arc3_nonregressive_stage0_gate.py`;
- both checks are hard requirements for `agi_cache` Stage-0;
- both control and treatment must satisfy server readiness;
- report details are persisted under Stage-0 telemetry.

## Verification

- ready server accepted;
- timeout/failed server rejected;
- zero-token warmup-only pair rejected;
- positive-token active pair accepted;
- AGI cache guard `0/1` Stage-0 fixtures pass;
- Kaggle Python suite: `497/497`;
- base Python suite: `497/497`.

No kernel was pushed and no scoring submission was made.
