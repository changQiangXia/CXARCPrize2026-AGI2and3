# ARC3 AGI Boys v83 Exact23 control

Recorded:

- UTC: `2026-10-31T07:50:00Z`
- UTC+8: `2026-10-31T15:50:00+08:00`
- Status: `held_exact_public_reproducibility_control`

## Why this control is necessary

All prior project candidates used a 45-cell AGI Boys-derived notebook with
optional modules, profile cells, circuit breakers, and project deployment
helpers. Those modules were disabled behaviorally but still changed:

- startup work;
- mounted-file and module setup;
- notebook admission and model deadlines;
- memory usage before serving;
- the exact execution path relative to the historical `35.35` run.

The archived public v83 source has only 23 cells. The same-source v86 run
failed cold start and scored `0.00`, proving that source identity alone does
not protect execution timing. A high-fidelity reproduction should therefore
remove project-only execution overhead.

## Candidate

- kernel: `intoxicatinglips/arc3-agi-boys-v83-exact23`
- directory: `kaggle_kernels/arc3_agi_boys_v83_exact23/`
- notebook SHA-256:
  `b9d357bbda90da8190d4bb778b352db0d40334b816ffcd0f2a1de561775c78a9`
- notebook bytes: `594,829`
- original public source SHA-256:
  `8221f1e64ad7d4c8b3ecbbcbd83f68c9469707246484b0bbcaa5254da809905e`
- canonical 23-cell source SHA-256:
  `fd2aacbce9d12da74fc884fbf52f49a1b982aa22980226222b46fa2af3b9ef49`
- historical public score: `35.35`

## Exactness contract

All 23 cell source strings are byte-identical to archived v83.

Only non-behavioral execution artifacts were removed:

- cell outputs;
- execution counts;
- papermill execution metadata.

The harness patch, setup environment, model paths, serving launcher, image and
animation settings, prompts, scheduler, benchmark runner, and diagnostics are
unchanged.

The notebook is `594,829` bytes, below Kaggle's 1 MB upload limit.

## Validation

- public source hash unchanged;
- public cell count `23`;
- candidate cell count `23`;
- all cell sources exact;
- canonical source hash exact;
- `setup_env` exact;
- outputs/execution state removed;
- nbformat valid;
- private, offline, RTX metadata;
- notebook under upload limit;
- no remote authorization in the manifest.
- full isolated regression at latest audit:
  `785 passed, 6 subtests passed`.

Artifacts:

- `kaggle_kernels/arc3_agi_boys_v83_exact23/candidate_manifest.json`
- `research/ARC3_AGI_BOYS_EXACT23_VALIDATION.json`

## Decision

This becomes the preferred **source-fidelity control** for any future AGI Boys
dev comparison.

It is not called a new score candidate: the historical `35.35` was one
stochastic run, and the v86 cold-start failure remains a material risk.

No push, dev, or scoring submission has been requested or performed.
