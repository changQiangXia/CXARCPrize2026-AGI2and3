# ARC3 Nonregressive Composite Matched Dev Request

> The current merge request is
> `research/DEV_REQUEST_MERGED_NONREGRESSIVE.md`. This file remains the
> safe-versus-v3 request and is not superseded for attribution purposes.

Recorded:

- UTC: `2026-10-25T13:34:56Z`
- UTC+8: `2026-10-25T21:34:56+08:00`

## Status

Local artifacts ready. Remote execution is **not authorized**.

- no kernel push performed;
- no remote dev run performed;
- no competition submission performed;
- no Kaggle polling performed.

## Requested pair

| Arm | Kernel | Profile | Local notebook SHA-256 |
|---|---|---|---|
| treatment | `intoxicatinglips/arc3-nonregressive-memory-composite` | `safe` | `be7a65a2ea370fa84f14c1705df24702f0f876d850783962155add93a637dffd` |
| control | `intoxicatinglips/arc3-nonregressive-v3-control` | `v3` | `9189f8c25a3f423cc0e0d1e1d185f3166038e3e184e0526f489d6f57633550e3` |

The two notebooks are generated from the same source. Exactly two source
cells differ:

1. title/identity text;
2. default `ARC3_COMPOSITE_PROFILE` literal, `safe -> v3`.

## Proposed Stage-0

Use the preregistered `stable_screen` panel and one paired pass per arm:

- treatment and control must use the same panel and pass index;
- validate records, telemetry, level-1 coverage, and circuit-breaker state;
- reject on invalid records, activation failure, level-1 coverage loss, or a
  game losing two levels;
- do not interpret one pass as score non-inferiority.

After Stage-0 passes, the existing eight-pass gate remains required:

`research/experiments/plans/composite_nonregression_8p.json`

Once both run directories exist, Stage-0 is evaluated locally with:

```bash
python -m src.arc3_nonregressive_stage0_gate \
  --control-run <v3-run-dir> \
  --treatment-run <safe-run-dir>
```

The gate requires profile status, an installed and untriggered circuit breaker
in both arms, and staged-retry telemetry in the safe arm. Missing telemetry is
a failure by default. If no safe game reaches action 120, schema presence is
enough; if any does, a real staged-retry checkpoint must also be observed.

## Budget note

This Stage-0 consumes two dev runs. The full eight-pass gate consumes sixteen
matched runs if executed exactly as preregistered, so it must be scheduled as
a separate decision after Stage-0 rather than bundled into this request.

## Approval boundary

Each kernel push and remote dev execution still requires explicit user
approval. The present document is a request, not authorization.
