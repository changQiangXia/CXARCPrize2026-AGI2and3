# ARC2 structural cross-expert candidate

Recorded:

- UTC: `2026-11-02T13:27:32Z`
- UTC+8: `2026-11-02T21:27:32+08:00`

Status: `aggressive_shadow_after_actual_ab_demotion`

External authorization: `none`

Update 2026-11-02 22:03 +08:00: the actual Evgen A/B replay demoted this
candidate. `3dc255db_0` was absent from both passes and high-quorum synthesis
missed pixels; the secondary hedge did not trigger for `4c7dc4dd`; horizontal
semantics did restore `b5ca7ac4_0`. The safe primary is now
`kaggle_kernels/candidate_arc2_evgen_structural_semantic/`.

## Candidate

`kaggle_kernels/candidate_arc2_evgen_structural_cross_experts/`

Kernel:

`intoxicatinglips/arc2-evgen-structural-cross-experts`

The candidate keeps the exact scored Evgen V21 dual-pass base and the
remote-dev-validated selector family. It changes only attempt 2:

1. Structural diversity selection chooses between the KGMon and probmul
   runner-ups, with the existing strict 3-of-4 cross-pass consensus stack.
2. An A/B pixel guard accepts a synthetic repair only when ten candidates from
   the two independent top-six pools support the new pixel. The earlier
   three-vote repair is retained for diagnostics, not deployment.
3. If the high-quorum repair is not usable and both passes agree on top 1, the
   generated pass-A runner-up remains as the diversity hedge. Generic
   three-vote synthetic grids are not committed.
4. A task-ID-blind horizontal framed-object expert runs only after every
   demonstration has been reproduced exactly. It abstains on unsupported
   layouts, ambiguous directions, changed backgrounds, or reconstruction
   mismatch.
5. Astra, exact-rule union, connector assembly, and 2x2 code-pack experts
   remain attempt-2-only. Each stage is staged and fail-open.

Attempt 1 stays pinned to the pass-A KGMon top-1. No task IDs or expected test
grids are used by the new inference code.

## Matched frozen-pool replay

The same 120-task / 172-output / 4,548-sample NVARC-A pool was used for every
row:

| Arm | Task-normalized units | Percentage | Known losses vs previous arm |
| --- | ---: | ---: | --- |
| KGMon top two | `31.8333` | `26.5278` | n/a |
| Existing consensus gate | `32.8333` | `27.3611` | none |
| Structural + strict consensus3 | `34.8333` | `29.0278` | none |
| + conservative A/B guard | `36.3333` | `30.2778` | none |
| + horizontal semantic expert | `37.3333` | `31.1111` | none |
| + Astra | `38.3333` | `31.9444` | none |
| + connector and code-pack | **`39.8333`** | **`33.1944`** | **none** |

The new outputs relative to structural selection are:

- `0934a4d8_0` from Astra;
- `3dc255db_0` from the pixel guard;
- `4c7dc4dd_0` from the secondary dual-metric runner-up hedge;
- `b5ca7ac4_0` from horizontal semantics;
- `cbebaa4b_0`, `cbebaa4b_1`, `f560132c_1` from sparse experts.

Public replacement audit by component:

| Component | Changed attempt-2 outputs | Net-new exact outputs | Note |
| --- | ---: | ---: | --- |
| high-quorum pixel repair | `10` | `1` | exact `3dc255db_0` |
| generated pass-A fallback | `12` | `0` | diversity hedge only |
| secondary dual-metric hedge | `3` | `1` | exact `4c7dc4dd_0` |
| horizontal semantics | `1` | `1` | `100%` public trigger precision |
| Astra | `1` | `1` | disjoint output |
| connector/code-pack | `3` | `3` | demonstration-complete |

Task-level paired bootstrap for final versus structural selection:

- delta `+4.1667` percentage points;
- 95% interval `[+1.2500, +7.9167]`;
- `P(delta > 0) = 0.99775`;
- six task units gained, zero lost.

This is a frozen local candidate-pool reference, not an estimate of the hidden
leaderboard score. The Evgen four-L4 scheduler can generate a different pool.

Against the previous Evgen structural-sparse composite (`37.3333` units), the
new package adds `3dc255db_0`, `4c7dc4dd_0`, and `b5ca7ac4_0`, reaching
`39.8333` on the same frozen candidate surface: `+2.5` task-normalized units
or `+2.0833` percentage points.

## Independent panels

The complete composite was replayed on seven additional panels:

| Panel | Structural | Pixel guard | Semantic | Astra | Final |
| --- | ---: | ---: | ---: | ---: | ---: |
| stress seed 1 | `1.0000` | `2.0000` | `2.0000` | `2.0000` | `2.0000` |
| stress seed 2 | `1.0000` | `1.0000` | `2.0000` | `2.0000` | `2.0000` |
| stress seed 3 | `0.0000` | `0.0000` | `1.0000` | `1.0000` | `1.0000` |
| targeted two-seed | `4.0000` | `4.0000` | `4.0000` | `4.0000` | `4.0000` |
| transformed support | `1.0000` | `1.0000` | `1.0000` | `1.0000` | `1.0000` |
| rank-fusion stress | `2.6667` | `2.6667` | `3.6667` | `3.6667` | `3.6667` |
| local TTT | `2.0000` | `2.0000` | `3.0000` | `3.0000` | `3.0000` |

Across all eight panels:

- final known losses versus structural selection: `0`;
- attempt-1 changes: `0`;
- malformed grids: `0`;
- pixel guard transfers a gain on stress seed 1;
- horizontal semantics transfers gains on four independent panels;
- sparse experts and Astra remain zero-loss.

The existing one-GPU Evgen A/B smoke was also replayed through the complete
cross-expert finalizer:

- fixed tasks: `c7f57c3e`, `800d221b`;
- Pass A: 16 files;
- Pass B: 14 `.second` files;
- structural, pixel, semantic, Astra, and final arms all solve `2/2`;
- pixel/semantic/Astra/sparse change zero outputs on this panel;
- attempt-1 changes and known losses: `0`.

This confirms that the actual Evgen `.second` pool is accepted by the guard and
that later expert failures do not erase the two structural solves.

## Why this is not a blind public-only merge

- The pixel guard uses only generated A/B candidates and score fields. It never
  reads solutions at inference.
- The conservative guard changes 25 public attempt-2 outputs: ten through
  high-quorum pixel synthesis, twelve through generated pass-A runner-ups, and
  three through the strict secondary dual-metric hedge. It reduces the earlier
  47-output version by nearly half while adding `4c7dc4dd_0`.
- The semantic expert is demonstration-complete and ID-blind. Its ablation
  causes known losses only when removed, not when enabled.
- All thresholds are fixed before this replay.
- The new mechanisms occupy different output keys on the public panel.
- The complete component stack was replayed on independent transformed and
  targeted panels rather than judged by the public score alone.

## Remaining risks

1. The pixel guard changes 25 public attempt-2 outputs for two net-new exact
   outputs. Ten changes use high-quorum synthesis, twelve use generated pass-A
   runner-ups, and three use dual-metric pass-B runner-ups; all observed panels
   remain nonregressive.
2. Horizontal semantics triggers once on the public evaluation split and zero
   times on the provided test-shaped sample. Its explicit training-demo
   verification is strong, but hidden trigger frequency is uncertain.
3. The full 120-task Evgen A/B scheduler parity remains unverified. The frozen
   pool is a selection reference, not an end-to-end model replay.
4. The package adds one CPU post-selector and one small semantic sweep. Both are
   bounded, but remote terminal status and pool counts still require dev.

The actual three-task Evgen A/B transfer run is recorded separately in
`research/ARC2_KEY3_AB_EXPERIMENT_PLAN_20261102.md`. Pass A completed all
three tasks; B is running serially.

## Artifacts and hashes

- notebook `316,696` bytes;
- notebook SHA-256
  `a11cdcbb7782665a55dc82fbbc13ad73c98df8719c4edd5189ae01163992fd18`;
- metadata SHA-256
  `10c93b3588016e283e2606c3cdc1233478902eaaace50b2b80ede394c86be914`;
- manifest SHA-256
  `73fed9a7024714db3b66b2afa0abb8248fec05c66774cfe6d69afcf895a26b4f`;
- machine audit:
  `research/ARC2_STRUCTURAL_CROSS_EXPERTS_20261102.json`;
- matched Evgen A/B smoke replay:
  `research/ARC2_EVGEN_CROSS_EXPERTS_SMOKE_AB2_20261102.json`;
- static validation:
  `research/ARC2_EVGEN_STRUCTURAL_CROSS_EXPERTS_VALIDATION.json`.

Full local regression: `267 passed in 38.70s`.

## Authorization

No kernel push, remote dev, dataset upload, or competition scoring submission
was performed. Dev and scoring both require separate explicit user approval.

Dev acceptance should require:

- terminal `COMPLETE`;
- `120` tasks / `172` outputs;
- both A and B pool counts present;
- attempt-1 changes `0`;
- every changed output exact;
- changed-wrong outputs `0`;
- no timeout, OOM, traceback, or malformed grid;
- pixel-guard and horizontal diagnostics present.
