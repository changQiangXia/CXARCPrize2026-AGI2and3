# ARC2 public symbolic refresher audit

Recorded:

- UTC: `2026-11-01T03:15:00Z`
- UTC+8: `2026-11-01T11:15:00+08:00`

Status: `reject_as_redundant_or_nonpredictive`

## Scope

Two public symbolic branches that had not been isolated in the latest local
comparison were replayed on all 120 public-evaluation tasks:

- Medvax verified geometry: border-ray/obstacle propagation and masked
  reflection, accepted only if every demonstration is reproduced exactly and
  every admitted program agrees on the test output;
- Piyush advanced strategy generator: a verified object, panel, symmetry,
  gravity, denoising and two-stage composition library.

The current Koushik + Astra control candidate was used as the comparison pool.
Labels were read only after predictions were produced.

## Verified geometry

CPU replay:

- trigger tasks: `2`;
- triggered outputs: `3`;
- exact triggered outputs: `3`;
- programs:
  - `0934a4d8`: `verified_masked_reflection:c8`;
  - `36a08778`: `verified_border_rays:r0`.

All three exact grids are already present in the current control candidate.
The overlay therefore changes zero outputs and adds zero coverage.

Decision: retain as a high-precision independent explanation, but do not add
it to the candidate. It is redundant with the incumbent.

## Advanced strategy library

Full public-evaluation replay:

- tasks: `120`;
- test outputs: `172`;
- exact outputs: `0`;
- elapsed CPU time: about `29.9s`;
- net-new exact grids over the current candidate pool: `0`.

Decision: reject. Its deeper strategy names do not compensate for the
ARC-AGI-2 distribution shift.

## Evidence boundary

These runs use public evaluation labels only for post-prediction scoring. No
evaluation label is visible to either solver.

No Kaggle API action, kernel push, dataset upload, dev run or scoring
submission was performed.

## Follow-up: Yuvraj 33.89-plus source

Downloaded one source snapshot for
`yuvrajlamba01/arc-agi2-sota-33-89-plus-cognitive-solver` and ran its
`Arc2SymbolicSolver.solve_verified_geometry` with demonstration-only inputs:

- public-evaluation: 2 triggers / 3 exact outputs / 0 wrong;
- provided test-shaped set: 0 triggers / 0 exact outputs;
- elapsed: `0.35s` evaluation, `0.08s` test-shaped.

The evaluation hits are the already-known `0934a4d8` and `36a08778`
geometries, so this does not add coverage to the current rule union. The
notebook's generic fallback rotations are not monotonic enough for our
`attempt_1` freeze and were not imported.
