# ARC3 Solved-Level Memory Dev Request

Recorded:

- UTC: `2026-10-22T19:10:45Z`
- UTC+8: `2026-10-23T03:10:45+08:00`

Status: versions 1 and 2 failed before model startup because the old base
launcher accepted an unusable CUDA driver path. A simultaneous RTX diagnostic
confirmed that the account could obtain an RTX PRO 6000 with working CUDA.
Version 3 ports the v9-proven launcher hardening and completed successfully.

- Pushed at: `2026-10-22T19:15:41Z`
- Kernel: `intoxicatinglips/arc3-franzen-memory-candidate`
- Failed version: `1`
- Failed at: `2026-10-22T19:15:41Z`
- First retry version: `2` (same CUDA self-check failure)
- Second retry version: `3`
- Second retry pushed at: `2026-10-22T19:27:22Z`
- Initial second retry status: `KernelWorkerStatus.RUNNING`
- Final v3 status: `KernelWorkerStatus.COMPLETE`
- Verification: `research/DEV_RUN_MEMORY_V3_VERIFICATION.md`
- Competition submission after explicit user approval:
  ref `57567132`, status `COMPLETE`, public score `30.23`, submitted
  `2026-10-23T16:44:12Z`.
- Receipt: `research/submission_receipt_57567132.json`.

## Purpose

Validate that the exact `dfranzen` v1 base plus the new solved-level memory
layer:

1. loads on the exact RTX PRO 6000 runtime;
2. captures at least one completed level;
3. asks once for a compact rule and captures it;
4. injects the memory block only at a real context trim;
5. falls back to the exact base if the memory integration is unavailable;
6. creates no competition submission.

This is an integration run, not an RHAE comparison.

## Candidate

- Kernel: `intoxicatinglips/arc3-franzen-memory-candidate`
- Notebook:
  `kaggle_kernels/candidate_duck_memory/candidate_duck_memory.ipynb`
- Notebook SHA-256:
  `7aec70b7e32ba81d1cd69c85f3facad8ab158676b79fe1e034f487aa4b7f0faf`
- Readiness:
  `research/ARC3_MEMORY_CANDIDATE_READINESS.json`
- Memory evidence:
  `research/ARC3_SOLVED_MEMORY_AUDIT.md`

Environment:

- private;
- internet disabled;
- GPU enabled;
- `NvidiaRtxPro6000`;
- `ARC3_SOLVED_LEVEL_MEMORY=1`;
- `ARC3_SLM_STRICT=0` so integration failure falls back to the base.

Dev execution uses the exact base non-RERUN branch:

- 10 public games selected by the frozen base exclusion list;
- one pass;
- concurrency `10`;
- per-game cap `25 * 60` seconds;
- no competition scoring path.

## Required log markers

- `SOLVED_LEVEL_MEMORY_STATUS {'installed': True, ...}`
- at least one `SOLVED_LEVEL_MEMORY recorded level=...`
- at least one `SOLVED_LEVEL_MEMORY asked level=...`
- at least one `SOLVED_LEVEL_MEMORY pinned: ... level(s)`
- no traceback that terminates the benchmark.

If no context trim occurs inside the dev slice, record the memory mechanism as
partially validated only; do not infer a score effect.

## Pass criteria

1. Kernel reaches `COMPLETE`.
2. Benchmark and event artifacts are parseable.
3. Every selected game receives an environment action.
4. The memory status artifact exists and reports `installed`.
5. At least one completed level is recorded.
6. No competition submission is created.

## Failure handling

- If installation fails, inspect the status artifact and hook compatibility.
- If levels are recorded but no trim occurs, do not extend the run blindly;
  use offline trace simulation to choose a longer targeted game.
- If memory causes an exception outside the fail-open guards, revert to the
  exact base before another run.

## Approval

Exact approval phrase:

`批准 ARC3 memory dev，不提交`
