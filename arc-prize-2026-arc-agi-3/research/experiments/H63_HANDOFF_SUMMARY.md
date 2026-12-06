# H63: Seven-field Handoff Summary

> Online-base blocker: H63 inherits adaptive-floor v1 (`57746633 = 0.00`).
> The prompt evidence remains valid, but the candidate must be re-based on the
> de-adapted H65 package before remote validation.

Registered at `2026-10-29 05:01 Asia/Shanghai`.

## Candidate

- Directory:
  `kaggle_kernels/arc3_adaptive_floor_handoff_summary/`
- Kernel:
  `intoxicatinglips/arc3-memory-v3-adaptive-floor-handoff-summary`
- Control: H62 compact summary
- Notebook SHA-256:
  `3551411ad6d6a11199a588e25b9ece3ee26d1c2b62ec0cc1b7140ef8329280fa`
- Notebook bytes: `671,488`

H63 changes only the summary prompt embedded in the H62 activation cell.
It asks for seven fixed labels in a fixed order: `CURRENT`, `VERIFIED`,
`REFUTED`, `OPEN`, `PLAN`, `BUDGET`, and `LIMITS`.

The H60 summary-replaces-history switch, 8,192-token summary interval,
summary-aware drain, dead-reasoning stub, adaptive context/image controller,
solved-level memory, embedded harness patch, scheduler, model, and gameplay
policy remain exact.

## Evidence

The first panel uses 40 checkpoints from the ten-game adaptive-floor matched
dev run. H63 versus H62:

- fact recall `+11.31pp`, game-cluster 95% interval
  `[+4.56pp, +18.80pp]`;
- field coverage `+32.14pp`, interval `[+24.64pp, +39.29pp]`;
- length ratio `0.784`.

The external holdout uses one checkpoint from each of the 25 public Tufa
transcripts. H63 versus H62:

- fact recall `+12.27pp`, interval `[+4.93pp, +20.47pp]`;
- field coverage `+44.57pp`, interval `[+37.14pp, +51.43pp]`;
- length ratio `0.987`.

The dev length is `53.56%` of generic. Fixed-label coverage is above `91%` on
both panels. Neither panel produced a board-dump summary.

The ten-game prompt evaluation was repeated on the startup-hardened base used
by H66/H68. H63 again beat H62: fact recall `+10.99pp`, field coverage
`+37.50pp`, and length ratio `0.826`.

Expanded evaluation (`2026-10-29 09:40 Asia/Shanghai`) tests 25 games at four
transcript positions per game, with a pre-registered game-hash split:

- 100 checkpoints: fact recall `+17.93pp`, field coverage `+41.57pp`;
- 17-game tune split: fact `+17.53pp`, field `+42.23pp`;
- fixed 8-game holdout: fact `+18.78pp` W/T/L `8/0/0`, field `+40.18pp`
  W/T/L `8/0/0`.

Four checkpoints hit the initial 384-token surrogate cap. At a 1024-token
rerun, handoff had no cap hits and a measured maximum of 407 tokens. Compact
still hit 1024 on two cases and emitted 2399/2492 characters.

## Pre-registered evaluation

Use one non-competition pass over the exact ten-game panel for each arm:

- control: H62 compact summary;
- treatment: H63 handoff summary.

Primary process metrics:

- summaries accepted / summary attempts;
- summaries with all seven fields;
- repeated-fact rate;
- summary character cap;
- tool or action starvation after summary;
- actions and wall-clock per completed level.

Primary outcome: paired official per-game score on the same ten games.

## Kill rule

Reject H63 if summaries are missing fields, exceed the 900-character target,
repeat facts materially, lose a completed level or full win, or cause action
starvation. Do not infer a score gain from the local prompt surrogate.

## Status

Builder, unique-anchor patch, notebook compilation, package/runtime validator,
development gate, and external holdout gate pass. No H62 or H63 kernel has
been pushed, and no remote dev or scoring submission exists.
