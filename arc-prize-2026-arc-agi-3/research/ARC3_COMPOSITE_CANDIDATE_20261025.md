# ARC3 Score-First Deterministic Composite

Recorded:

- UTC: `2026-10-25T11:41:00Z`
- UTC+8: `2026-10-25T19:41:00+08:00`

## Purpose

Create one score-first candidate from deterministic mechanisms that survived
local falsification, without using the daily competition submission as a
mechanism probe.

This is the next locally incubated candidate. It is not authorized for a
remote dev push or competition submission.

## Candidate

Kernel ID:

`intoxicatinglips/arc3-score-first-deterministic-composite`

Directory:

`kaggle_kernels/candidate_duck_memory_composite_top3_phase_goal_epistemic_lean/`

Notebook SHA-256:

`d78a07fbbdfccbebd4733e4b9c2590513389037258b6f6c5bdfce5a9898524ac`

The candidate stacks:

- solved-level memory;
- all-history top3 control candidate prior;
- level-1 early fork and one-shot action-140 retry;
- lossless frontier evidence and evidence-linked playbook;
- prediction-checked queues and reversible runtime guards;
- functional object roles and competing goal hypotheses;
- hierarchical effect lookup and deterministic scene routing;
- bounded candidate generation and advisory supervisor;
- exact observed-history world-model verification;
- phase-aware reversible no-op/HUD failure memory;
- model-authored goal predicates verifier.

The prompt/memory layer, runtime action guard, and sandbox verifier occupy
separate integration surfaces. The prediction-checked queue and frozen solver
remain authoritative.

## Explicit exclusions

The following remain disabled:

- learned effect and click autonomous policies, after complete-game
  regressions;
- recovery-hint ranking, which underperformed random legal-action control;
- action-step-mod-4 phase keys, which retain a known later-success conflict;
- R100 memory compression, because it is a representation alternative rather
  than a composable module;
- autonomous frontier or modality fallback policies rejected by prior audits.

## Validation

- static and component runtime validator: pass;
- combined mocked runtime installation: pass;
- local runner preflight: pass;
- Kaggle upload size after lossless embedded-file compression:
  `595057` bytes, below the `1,000,000`-byte server limit;
- top3 prior present as evidence, not a command;
- phase guard resolves to `context`, history `3`, hints off;
- goal predicate is advisory and blocks action calls during evaluation;
- learned effect/click tools absent from the active epistemic tool set;
- no environment action is executed by verification;
- base Python suite: `383/383` pass;
- isolated Kaggle Python suite: `383/383` pass;
- artifact manifest and embedded-module hashes match.

## Local evaluation status

The candidate has **not** run on `public_full`, `stable_screen`, `hard_tail`,
`parametric_25`, or `skyfall_generated`. No RHAE, completed-level, multi-pass,
or game-cluster result exists.

The local environment and panel wiring pass preflight, but an end-to-end local
candidate evaluation requires the exact production model serving stack, which
cannot be deployed reliably in the local 32 GiB vGPU. Engineering readiness
must not be described as local-screen success.

Readiness artifacts:

- `research/ARC3_COMPOSITE_CANDIDATE_READINESS.json`
- `research/ARC3_COMPOSITE_INTEGRATION.json`
- `research/ARC3_COMPOSITE_LOCAL_PREFLIGHT.json`

## Claim boundary

This candidate has no complete-game or remote score. The scored `30.23`
observation belongs to `candidate_duck_memory`, not this composite. Confirmed
delta versus `30.23` remains `0.00`.

## Dev push

Kernel version 1 was pushed at `2026-10-25T12:05:09Z`; it failed before model
startup because the source bundle mount path differed from the inherited fixed
path. Version 2 adds fail-closed multi-path input resolution and was pushed at
`2026-10-25T12:07:19Z`. Version 2 resolved the source bundle and models but
failed before model startup because competition wheels still used the legacy
competition mount. Version 3 resolves `arc_agi_3_wheels` and its sibling
`environment_files` from the actual mount and was pushed at
`2026-10-25T12:09:03Z`. The first push attempt
was rejected before creating a version because the uncompressed notebook was
1.52 MB, above Kaggle's 1 MB source limit. Large `%%writefile` cells are now
losslessly compressed and hash-verified; the accepted notebook is 595,057
bytes.

No submission was made.

## Next evaluation

1. Use the nearest deterministic lean stack and the same notebook with phase
   guard and goal verifier disabled as local sensitivity references.
2. Run the local deterministic and trace-replay gates before any remote dev.
3. If complete-engine evaluation remains unavailable locally, use a bounded
   remote dev only after explicit approval.
4. Do not submit until a paired score/safety gate passes and the user explicitly
   authorizes competition submission.
