# ARC3 Adaptive Candidate Three-Pass Repeat Audit

Recorded:

- UTC: `2026-10-28T16:49:00Z`
- UTC+8: `2026-10-29T00:49:00+08:00`
- Scope: `adaptive`, `adaptive_floor`, and `v3` candidate artifacts
- Remote actions: none

## Result

The complete three-pass local audit was executed three independent times. The
three JSON outputs were byte-identical:

```text
af58724956b010426a9eebdb1b45e0e842f67a0c7001f4f0fde47e47b732ae77
af58724956b010426a9eebdb1b45e0e842f67a0c7001f4f0fde47e47b732ae77
af58724956b010426a9eebdb1b45e0e842f67a0c7001f4f0fde47e47b732ae77
```

Supporting verification:

- full project suite: `536 passed, 6 subtests passed`;
- new focused suite: `23 passed`;
- `kaggle-score-climb` doctor: `16 PASS / 1 allowed WARN / 0 FAIL`.

## Pass 1 — Structure and packaging

`26/26` checks passed:

- all notebooks satisfy `nbformat`;
- metadata, manifest, notebook, and README hashes match;
- every notebook is below Kaggle's byte limit;
- all embedded targets are unique;
- every embedded Python payload compiles;
- every executable notebook code cell compiles;
- all private/offline metadata is correct;
- the three variants differ only in the default profile cell;
- each adaptive variant has exactly one allowed profile-cell difference from
  the `v3` control.

## Pass 2 — Packaged runtime behavior

`16/16` checks passed:

- embedded profile cells execute for `v3`, `adaptive_floor`, and `adaptive`;
- `v3` explicitly disables adaptive context;
- floor and adaptive profiles enable the controller;
- high-risk prediction, replay, and multi-pass mechanisms are not active;
- all 39 registry entries are present;
- the packaged controller installs successfully;
- dynamic drain is per-agent and remains bounded;
- cache usage is observed;
- image downshift is exercised;
- telemetry is produced.

## Pass 3 — Deployment and policy

`30/30` checks passed:

- exact competition slug, model sources, and BYOD digest;
- RTX PRO 6000 machine shape;
- private kernel and internet disabled;
- no competition-submit call;
- no external download command;
- no secret/token patterns;
- all manifest remote-authorization flags remain false;
- executable URLs are limited to localhost and Kaggle's internal gateway.

## Issues Found and Fixed During Audit

1. Fixed context drain was still `58,368` regardless of dynamic budget. It now
   scales at `49%` of the active budget, bounded to `24,576..58,368`, through a
   per-agent `ContextVar`.
2. The first structural scanner mistakenly tried to compile Markdown cells.
   The scanner was corrected to compile only code cells; the rerun passed.
3. Registry runtime simulation initially omitted inherited base setup flags.
   The audit now merges the actual base runtime profile before classifying
   mechanism modes.

## Residual Risk

This proves local artifact integrity, packaged runtime logic, permissions, and
deterministic repeatability. It cannot prove:

- RTX worker admission;
- model mount latency in Kaggle's current cache state;
- real SGLang behavior under ten concurrent streams;
- hidden-game score transfer.

Those require an explicitly approved Kaggle dev run.
