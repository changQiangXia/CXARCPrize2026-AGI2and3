# ARC3 Original Memory-v3 + Startup Dev Request

Status: **WAITING FOR USER APPROVAL**

## Exact Request

Push and run this private kernel once in the non-competition dev path:

- kernel: `intoxicatinglips/arc3-memory-v3-startup-hardened`
- candidate directory:
  `kaggle_kernels/arc3_memory_v3_startup_hardened`
- notebook SHA-256:
  `fb16f76667f120f566e6419095739a24156989d22e465e7f68fd41721a73e5e1`
- expected accelerator: `NvidiaRtxPro6000`
- one pass
- do not create a competition submission

Recommended approval phrase:

`批准 ARC3 original memory-v3 + startup dev，不提交`

## Purpose

Validate only the execution hardening on top of the exact scored `30.23`
memory-v3 policy:

1. startup preflight passes on RTX PRO 6000;
2. model server reaches ready without releasing a dead scorecard;
3. all ten selected dev games produce environment actions;
4. solved-level memory remains installed and captures/pins rules;
5. KA/GW/preflight markers are present;
6. no optional policy mechanism is active;
7. no fatal/startup/mount/context exception occurs;
8. no competition submission exists.

## Hard Failures

Reject immediately if any occurs:

- wrong GPU or missing draft/target shards;
- startup preflight failure;
- server health remains loading and the run executes warmup-only;
- any game has zero environment actions;
- memory is not installed;
- fewer than one solved-level record or one captured rule;
- KA/GW markers missing;
- unexpected optional policy mechanism active;
- CUDA error, OOM, mount failure, traceback, missing game, or crashed run;
- any competition submission is created.

## Non-Gates

Do not use the ten-game dev mean to judge score improvement or regression.
Dev is an execution and activation test only.

## Claim Boundary

This request does not authorize scoring. The hardened candidate has no online
score, and no delta over `30.23` is claimed.
