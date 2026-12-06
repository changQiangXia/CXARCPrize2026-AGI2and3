# ARC2 Woguoat triple-pass pixel/Astra composite

Recorded:

- UTC: `2026-10-31T11:34:00Z`
- UTC+8: `2026-10-31T19:34:00+08:00`
- Status: `held_seed2_failed_replication`

## Verified control

Public source:

`woguoat/arc2-nvarc-full-cost-sota-triple-pass`

- version `1`;
- public score **31.94**;
- notebook SHA-256
  `97b69e53f6642f8f045380f40180773618c879b05dee7f4932822d06efcba3fb`;
- same Qwen3-4B checkpoint already present locally;
- full-cost scheduler, length-grouped DFS, pooled residual pass and error
  isolation.

The source is archived as an exact 11-cell control.

## Rejected selector

Replacing global pooled `score_kgmon` selection with q=0.4 rank fusion was
buildable, but paired replay over the same A+B candidate pool regressed:

- control `27.361`;
- rank fusion `26.944`;
- delta `-0.417`;
- lost `7ed72f31_0`;
- no gains.

That treatment is rejected and is not the candidate.

## Retained CPU overlays

### Pixel guard

Keep global pooled `score_kgmon` attempt 1. First apply a high-quorum repair
when at least 10 of the 12 Pass A/Pass B top-six candidates agree on the
alternative pixel. Otherwise apply the guarded repair when at least three of
the four top-two candidates agree. If the resulting guard duplicates
`attempt_1` or `attempt_2`, and both passes have the same top-1 candidate, fall
back to Pass-A rank-2 to avoid losing the calibrated diverse attempt.

Paired public-evaluation replay:

- score `29.028` versus `27.361`;
- delta `+1.667`;
- gained `3dc255db_0`, `b5ca7ac4_0`;
- lost none.

### Astra structural expert

The previously validated CPU expert promotes a demonstrated
rectangle-reconstruction rule with leave-one-out, model-uniqueness and
confidence gates.

Paired evidence:

- gained `0934a4d8_0`;
- lost none;
- delta `+0.833`.

The two gains are disjoint. Applying both to the same control gives:

| Arm | Score | Delta | Gains | Losses |
|---|---:|---:|---:|---:|
| Global KGMon control | 27.361 | 0.000 | 0 | 0 |
| Pixel guard | 29.028 | +1.667 | `3dc255db_0`, `b5ca7ac4_0` | 0 |
| Pixel + Astra | **29.861** | **+2.500** | `0934a4d8_0`, `3dc255db_0`, `b5ca7ac4_0` | **0** |

Task bootstrap for the composite: `[0.0, +5.833]`.

The private delta now reaches the pre-registered `+2.5` MDE. It still requires
successful candidate-generation/integration confirmation before it can be
treated as dev-ready.

## Candidate construction

Control and treatment contain:

- exact model, TTT, DFS, scheduler, starter, diagnosis and submission logic;
- pixel guard in the decoder;
- Astra modules inserted unchanged;
- finalizer runs Astra fail-open first, then applies pixel guard only to
  non-expert-promoted outputs;
- `attempt_1` is never changed;
- expert promotions are protected dynamically without hard-coded task IDs.

Treatment:

- 14 cells;
- notebook SHA-256
  `953fe52425bc9624c50cf6e73883d0029a38c3b007d7c6d7dfc25143eaf93ed2`;
- all `%%writefile` modules compile;
- private, offline, NvidiaL4 metadata.

## Current local gate

A one-worker local TTT smoke is running on the four standard commit tasks:

- `0934a4d8`;
- `36a08778`;
- `981571dc`;
- `aa4ec2a5`;
- serial training only;
- no network or Kaggle action.

Runner PID at launch: `258590`.

Completion must prove:

- all four tasks produce candidates;
- the finalizer loads and writes a complete two-attempt submission;
- pixel overlay leaves attempt 1 exact;
- Astra either promotes or fails open without corrupting the submission;
- local score/schema audit passes.

## Local smoke result

Completed UTC `2026-10-31T12:37:00Z`.

- main queue: `4/4`;
- tail reruns: `3`;
- candidate files: `130`;
- no timeout;
- GPU returned to `1 MiB / 0%`.

| Arm | Local task units | Percentage |
|---|---:|---:|
| Global KGMon control | 3/4 | 75.0 |
| Pixel guard only | 3/4 | 75.0 |
| Pixel + Astra composite | **4/4** | **100.0** |

Astra promoted exactly `0934a4d8:0` with the expected confidence
`101`-vs-`9`, and no other output changed.

Replay checks all pass:

- four task rows and five output rows exact;
- grids valid;
- attempt 1 unchanged for control, pixel and composite;
- expert promotion applied;
- output schema complete.

This four-task smoke validates generation and finalizer integration. It does
not estimate hidden score.

## Promotion state

The candidate now has:

- exact-source public control `31.94`;
- paired 120-task private delta `+2.5`, three gains and zero losses;
- task bootstrap `[0, +5.833]`;
- successful real four-task local TTT integration;
- `81` passing local tests.

This briefly reached the matched-dev review gate, but the second stress seed
below revoked that readiness. No push or dev has been performed.

Machine readiness gate:

- `research/ARC2_WOGUOAT_PIXEL_ASTRA_READINESS.json`;
- decision `held_seed2_failed_replication`;
- all push/dev/scoring authorizations remain false.

Independent transformed stress panel:

- 4 tasks / 5 outputs;
- source carriers `3dc255db`, `b5ca7ac4`, plus two controls;
- control `25.0`;
- treatment `50.0`;
- gained `tx17fafab979_0` (the transformed `b5ca7ac4` output);
- zero losses;
- decision `advance_pixel_mechanism`.

The rank-2 fallback was added because the first stress run had a recoverable
`b5ca` oracle but the pure pixel guard did not activate. The fallback fixes
that structural failure without creating a loss on the full 120-task replay.

## Second-seed robustness failure

A second A/B seed pair was run on the same independent stress panel:

| Arm | Score | Gained | Lost |
|---|---:|---|---|
| control | 25.0 | 0 | 0 |
| pixel treatment | 25.0 | 0 | 0 |

The transformed `b5ca` output again had an oracle in the full candidate pool,
but this time the truth was only Pass-A rank-5 and absent from Pass-B. The
rank-2 fallback therefore could not recover it. The panel decision is
`kill_seed2_no_replication`.

This revokes dev readiness:

- the mechanism is positive on the first stress seed;
- it does not reproduce on the second seed;
- the current candidate remains an offline research candidate only.

Do not infer that the `b5ca` gain is general; a future selector needs a
defensible low-rank candidate verifier rather than another pixel threshold.

## Authorization

No push, retry, dev, scoring, or submission is authorized.

## Artifacts

- exact control:
  `kaggle_kernels/arc2_woguoat_triple_pass_exact/`
- rejected rank-fusion treatment:
  `kaggle_kernels/arc2_woguoat_triple_pass_rank_fused/`
- retained composite:
  `kaggle_kernels/arc2_woguoat_triple_pass_pixel_astra/`
- builder:
  `src/build_arc2_woguoat_pixel_astra_candidate.py`
- validator:
  `src/validate_arc2_woguoat_pixel_astra_candidate.py`
- paired replay:
  `src/audit_arc2_woguoat_pixel_astra_composite.py`
- machine replay:
  `research/ARC2_WOGUOAT_PIXEL_ASTRA_COMPOSITE_20261031.json`
