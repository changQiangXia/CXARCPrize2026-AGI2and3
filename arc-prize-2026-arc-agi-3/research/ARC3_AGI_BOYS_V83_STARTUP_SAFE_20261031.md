# ARC3 AGI Boys v83 Startup Safe

Recorded:

- UTC: `2026-10-31T08:00:00Z`
- UTC+8: `2026-10-31T16:00:00+08:00`
- Status: `held_startup_reliability_treatment`

## Motivation

The historical AGI Boys v83 source scored `35.35`, while the source-identical
v86 run scored `0.00` after the model was not ready at the 721-second notebook
deadline. This is a catastrophic left-tail risk independent of gameplay policy.

The previous 45-cell project control disabled optional gameplay layers but
still changed startup work, mounted-file setup, module loading, and admission
timing. The exact23 control fixed source fidelity. This candidate adds back
only submission-mode startup reliability.

## Exact pair

Control:

- `intoxicatinglips/arc3-agi-boys-v83-exact23`
- SHA-256:
  `b9d357bbda90da8190d4bb778b352db0d40334b816ffcd0f2a1de561775c78a9`

Treatment:

- `intoxicatinglips/arc3-agi-boys-v83-startup-safe`
- directory: `kaggle_kernels/arc3_agi_boys_v83_exact23_startup_safe/`
- notebook SHA-256:
  `6939912fb8f202af9b1222710e27c7c7e466160c76d68c91a5ffc2eca7fb25c3`
- notebook bytes: `597,286`

Only cells `4` and `20` change.

## Patch contract

Cell 4:

- server startup timeout `720 -> 3300s`;
- initial analyzer HTTP retry grace `900 -> 3300s`.

Cell 20:

- gateway readiness wait `600 -> 3600s`;
- competition game-list collection retries five times;
- live start RESET retries four times;
- per-game runtime is bounded by the original competition deadline.

The live-start retry is installed only for a real competition rerun. Offline
dev behavior is unchanged.

## Preserved exactness

- 23-cell structure;
- harness patch;
- model and draft paths;
- model serving launcher and sampler settings;
- prompts;
- vision and animation settings;
- scheduler formula and ten-stream concurrency;
- solved memory policy;
- no-op/stale-state guards;
- action policy;
- game runtime and benchmark mechanics.

No optional project module, memory, tool, scheduler formula, or prompt layer
is added.

## Validation

- exact23 control hash unchanged;
- only cells `[4, 20]` differ;
- harness patch exact;
- no cells added;
- timeout, HTTP, gateway, game-list, start-RESET, and deadline anchors present;
- metadata private, offline, RTX;
- notebook under 1 MB;
- no submit call;
- nbformat valid;
- live start-RESET retry mock: first failed environment is reused and reset
  on attempt two without creating a second game;
- validator all pass.
- focused exact23/startup tests: `5 passed`;
- full isolated regression: `785 passed, 6 subtests passed`.

### Ready-time evidence

Across 31 distinct observed model-ready times in local remote logs:

- min `514s`;
- median `1357s`;
- max `2479s`;
- `26/31` exceeded the original `720s` deadline;
- one recorded 720-second deadline released the benchmark while the server was
  still loading.

The selected `3300s` startup/HTTP grace covers the observed maximum with about
`821s` margin.

Evidence:

- `research/ARC3_STARTUP_READY_DISTRIBUTION_20261031.md`
- `research/ARC3_STARTUP_READY_DISTRIBUTION_20261031.json`

Artifacts:

- `kaggle_kernels/arc3_agi_boys_v83_exact23_startup_safe/candidate_manifest.json`
- `research/ARC3_AGI_BOYS_V83_STARTUP_SAFE_VALIDATION.json`

## Decision

This is the cleanest future startup-reliability A/B:

```text
exact23 control
vs
exact23 + submission startup/retry patches
```

It is held because worker admission and cold-start recovery cannot be proven
locally, and healthy-path score should be unchanged. No push, dev, or scoring
submission has been requested or performed.

## Dev push update

On `2026-11-01T05:21:43+08:00`
(`2026-10-31T21:21:43Z`), version 1 was pushed as a non-scoring dev run:

- URL:
  `https://www.kaggle.com/code/intoxicatinglips/arc3-agi-boys-v83-startup-safe`
- initial observed status: `KernelWorkerStatus.RUNNING`
- scoring approval: none
- scoring submitted: no
- receipt:
  `research/ARC3_DEV_PUSH_STARTUP_SAFE_20261101.json`

This supersedes the earlier statement that no push or dev submission had been
performed.

### Runtime failure and v2 fix

Version 1 failed before model loading. Kaggle's serving venv inherited a
system `sitecustomize` that required the missing `wrapt` package and accepted
an unusable bundled CUDA driver; the startup self-check therefore reported
`torch.cuda.is_available() == False`.

Version 2 adds only serving-runtime hardening already proven in the project's
successful v9 lineage:

- isolate `sitecustomize` through a clean `PYTHONPATH`;
- always replace bundled `libcuda` stubs with a non-empty host driver;
- link both `libcuda.so` and `libcuda.so.1`;
- include host NVIDIA and GLVND library paths.

The resulting notebook changes cells `[4, 12, 20]`; no gameplay cell changes.
The notebook SHA-256 is
`c8f8c90595f8c0b821c97d73be7198fabff86d72b9e401ec2c6bd78a81d2b34d`.
The targeted tests pass (`10/10`), the full suite passes
(`785 passed, 6 subtests passed`), and version 2 was pushed as a non-scoring
dev run. No scoring submission is authorized.
