# ARC3 Phase-Aware Failure Memory Dev Request

Status: local-ready; remote request not authorized.

## Question

Does reversible phase-aware no-op/HUD failure memory improve completed levels
or RHAE relative to the otherwise identical deterministic epistemic lean arm?

## Matched arms

Shared notebook:

`kaggle_kernels/candidate_duck_memory_fork_retry_frontier_epistemic_lean_phasefail/`

- control: `ARC3_PHASE_FAILURE_GUARD=0`
- treatment: `ARC3_PHASE_FAILURE_GUARD=1`

Treatment configuration:

```text
ARC3_PHASE_FAILURE_HINTS=0
ARC3_PHASE_FAILURE_HISTORY=3
ARC3_PHASE_FAILURE_MAX_KEYS=128
ARC3_PHASE_FAILURE_HINT_LIMIT=2
```

All other switches, model sources, serving code, games, passes, time budget,
and scheduler must match.

## Output validation

Control:

```bash
python3 -m src.validate_arc3_frontier_dev_output \
  RUN_DIR --expect-epistemic --lean-epistemic
```

Treatment:

```bash
python3 -m src.validate_arc3_frontier_dev_output \
  RUN_DIR --expect-epistemic --lean-epistemic --phase-failure-memory
```

## Required telemetry

- environment actions per game and per level;
- completed levels and full-game RHAE;
- `phase_failure_records`;
- `phase_failure_blocks`;
- `phase_failure_overrides`;
- `phase_failure_invalidations`;
- `phase_failure_witness_hints`;
- `phase_failure_fallback_hints`;
- `phase_failure_evictions`;
- actions that succeed immediately after a phase-memory refusal;
- tokens, wall-clock, timeouts, first-action coverage, and artifacts.

## Local evidence boundary

The public pass-0 audit contains 3,720 actions and found:

- 62 repeated failure groups across 17 games;
- 303 potential repeated no-op/HUD actions;
- zero groups with a later gameplay success when keyed by the previous three
  observable action/effect transitions.

This is an opportunity count, not a live-policy result.

An exact-engine one-step audit of the disabled hint policy found a first-hint
gameplay-change rate of `72.6%` versus `77.2%` for random legal-action
expectation; the paired game-bootstrap lower bound was `-16.67` percentage
points. Hints must not be enabled in this arm.

## Promotion and kill

Promotion requires the existing completion-first gate:

- paired mean RHAE improvement of at least `+1.0`;
- completed-level gains are supporting evidence and cannot bypass the score
  gate;
- no game losing two or more levels;
- no level-1 coverage regression;
- no timeout, first-action, schema, or artifact regression;
- zero permanent blacklists and zero malformed override paths.

Early kill:

- the treatment never blocks after a complete pass;
- `ARC3_PHASE_FAILURE_HINTS` is nonzero;
- a successful action cannot be recovered by the explicit override;
- memory exceeds 128 keys or survives a level transition;
- a refusal increases wall-clock enough to reduce actions or levels versus
  control;
- the result depends on one game or one pass.

Do not push, run, or submit without explicit approval.
