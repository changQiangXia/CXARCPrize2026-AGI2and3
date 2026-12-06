# ARC2 horizontal framed-object motion expert

Recorded:

- UTC: `2026-10-31T14:43:16Z`
- UTC+8: `2026-10-31T22:43:16+08:00`
- Status: `validated_component_not_dev_ready`

## Discovery

The third independent seed diagnostic showed that the transformed
`b5ca7ac4` truth remained below both top-2 pools:

- Pass A rank `4`;
- Pass B rank `3`;
- control not solved;
- no timeout or malformed output.

This closes the current pixel/rank-2 selector family, but the candidate
generation evidence points to a stronger option: solve the demonstrated
symbolic rule directly instead of trying to rank a low-confidence neural
candidate.

## Learned mechanism

The expert is task-ID blind and recognizes a grid composed of solid rectangular
frames with a uniform interior. It:

1. infers the background colour from the grid;
2. detects a complete non-overlapping cover of framed objects;
3. requires the cover to reconstruct the input exactly;
4. learns one horizontal direction per border colour from the demonstrations;
5. requires every demonstration to be reproduced pixel-for-pixel;
6. packs same-direction objects to the corresponding edge, allowing opposite
   directions to pass while preserving vertical overlap constraints;
7. abstains on any ambiguity, mismatch, uncovered foreground, or invalid final
   overlap.

The implementation is:

- `src/arc2_horizontal_motion_expert.py`;
- `tests/test_arc2_horizontal_motion_expert.py`.

## Public safety scan

Across all 120 public evaluation tasks:

- applicable tasks: **1** (`b5ca7ac4`);
- exact test predictions: **1/1**;
- misses: **0**;
- all other tasks abstained.

Thus the public mechanism is both high precision and deliberately low coverage.

## Paired public replay

Against the existing de-duplicated control pool:

| Arm | Score | Delta | Gains | Losses |
|---|---:|---:|---|---|
| control | 27.361 | 0.000 | none | none |
| horizontal expert | 28.194 | **+0.833** | `b5ca7ac4_0` | none |
| expert + Astra | **29.028** | **+1.667** | `0934a4d8_0`, `b5ca7ac4_0` | none |

The expert and Astra gains are disjoint. `attempt_1` remains unchanged.

The two-gain composite is below the pre-registered `+2.5` / three-gain
promotion threshold, and its bootstrap is `[0, +4.167]`. It is not
dev-ready.

## Independent transformed seeds

The same transformed task was evaluated under three independent A/B TTT seed
pairs:

| Seed | Control | Expert | Delta | Gains | Losses |
|---|---:|---:|---:|---|---|
| seed 1 | 25.0 | 50.0 | +25.0 | `tx17fafab979_0` | none |
| seed 2 | 25.0 | 50.0 | +25.0 | `tx17fafab979_0` | none |
| seed 3 | 0.0 | 25.0 | +25.0 | `tx17fafab979_0` | none |

This is the first local mechanism in the current ARC2 line that recovers the
previously low-rank truth under every independent TTT seed instead of relying
on a lucky candidate rank.

## Decision

Keep the expert as a validated semantic component. It is materially stronger
and safer than the failed rank-2 fallback, but one public output is not enough
for a remote-dev request.

## Local candidate integration

Built:

- `kaggle_kernels/arc2_woguoat_triple_pass_semantic_pixel_astra/`;
- 15 cells;
- notebook SHA-256
  `96dda86fe361afe8924cdb89a62af20222c34657ba2b85ae2dd9974aeb37b93a`.

Execution order:

1. exact global KGMon control;
2. horizontal framed-object expert;
3. fail-open Astra expert;
4. hierarchical pixel guard only on outputs not protected by either expert.

The existing four-task TTT outputs were replayed through the new finalizer:

- horizontal expert abstained on all four commit tasks;
- Astra promoted `0934a4d8:0` with confidence `101` versus `9`;
- control `3/4`;
- semantic-only `3/4`;
- semantic + Astra + pixel composite `4/4`;
- all grids, output counts, and attempt-1 preservation checks pass.

This confirms integration behavior but does not prove a hidden-score gain.

## Provided-test coverage gate

The expert was evaluated without labels on all available split inputs:

| Split | Tasks | Triggered | Exact |
|---|---:|---:|---:|
| training | 1,000 | 0 | n/a |
| public evaluation | 120 | 1 | 1 |
| provided local test split | 240 | **0** | available via training |

This overturns the promotion hypothesis: the expert improves a public
evaluation task but has zero trigger coverage on the provided local test
inputs. The 240 local test IDs and test examples are identical to entries in
the public training split, so this is a schema-test sample rather than proof
about the private rerun. It is still insufficient transfer evidence.

The same audit was applied to the existing Astra expert:

- provided-test tasks: `240`;
- provided-test outputs: `259`;
- confident predictions: **0**;
- abstentions: `259`;
- errors: `0`.

Both symbolic overlays therefore have zero provided-test coverage.

Decision: `reject_no_provided_test_coverage`.

Next local work:

1. require every deterministic postprocessor to trigger on a test-like sample
   and public evaluation before investing in tuning;
2. search for mechanisms that cover independent public-evaluation tasks and
   remain
   demonstration-complete on an independent split;
3. retain this expert only as a counterexample to public-only optimisation.

No Kaggle API request, kernel push, dev run, dataset upload, or scoring
submission was performed.

## Evidence

- machine audit:
  `research/ARC2_WOGUOAT_HORIZONTAL_MOTION_COMPOSITE_20261031.json`
- public 120-task scan: only `b5ca7ac4` was applicable and exact;
- transformed seed results are embedded in the machine audit;
- seed-3 low-rank diagnostic:
  `research/ARC2_WOGUOAT_LOWRANK_SEED3_20261031.json`;
- semantic candidate readiness:
  `research/ARC2_WOGUOAT_SEMANTIC_PIXEL_ASTRA_READINESS.json`;
- four-task replay:
  `kaggle_kernels/arc2_woguoat_triple_pass_semantic_pixel_astra/local_work/local_semantic_composite_replay.json`;
- provided-test coverage audit:
  `research/ARC2_SEMANTIC_TEST_COVERAGE_20261031.json`.
