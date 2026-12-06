# ARC2 source binding and stable scoring seed

Recorded:

- UTC: `2026-11-01T23:07:30Z`
- UTC+8: `2026-11-02T07:07:30+08:00`

Status: `source_binding_candidate_built`

## Why this pass exists

The remote staged-LOO package reached `COMPLETE` but only reproduced
`800d221b_0` and `eee78d87_0`; `31f7f899_0` missed. The remote package also
used `hash(bk) % 1024**2` for scoring-augmentation seeds, while the local
panel runner used CRC32 stable seeds.

The public discussion
[`742027`](https://www.kaggle.com/competitions/arc-prize-2026-arc-agi-2/discussion/742027)
documents this exact source of run-to-run variance: Python string hashes are
salted per process unless `PYTHONHASHSEED` is fixed.

There is also a source mismatch:

- local cached controls and staged panels use the NVARC adaptive source
  `kaggle_kernels/candidate_nvarc_adaptive/local_work/`;
- the remote Koushik staged package is built from the older Koushik parent
  source.

The two sources are not interchangeable. A local gain from one source cannot
be attributed to the other.

## Stable-seed control

A staged Koushik candidate with the single change
`hash(bk) % 1024**2` -> `stable_seed(bk)` was built:

`kaggle_kernels/candidate_arc2_koushik_staged_loo_stable_seed_object_union_skip/`

Notebook SHA-256:
`82eaef31c02d5cf3e6516d26e848be3c82de8b2cf7d0c07c424f631c1a095c7c`

Its direct matched local panel reproduced the remote `31f7f899` miss. The
stable seed alone therefore does not explain or repair that missing gain.
That candidate is retained as evidence, not promoted.

## Source-bound NVARC staged candidate

A new candidate now binds staging to the exact NVARC source used by the local
control and task-LOO panels:

`kaggle_kernels/candidate_arc2_nvarc_staged_loo/`

Kernel:

`intoxicatinglips/arc2-nvarc-staged-loo`

Properties:

- control notebook SHA-256:
  `d009f9f4b23677521e784c92264f177b35e490d2fc3313975f61190291dbef57`;
- ordinary per-task TTT preserved;
- staged 24-row leave-one-demonstration-out continuation;
- LOO learning rate `1e-5`;
- stable CRC32 scoring augmentation seed;
- Pacer tails remain enabled by default;
- rank-fusion selector and submission-completeness checks preserved;
- no remote authorization.

Candidate hashes:

- notebook SHA-256:
  `36d1f8be2ff0d3eea03167f582d4e7cd6107757099c7f909a2a65efaa6302901`;
- metadata SHA-256:
  `9ee2b8f42ebb8ed771603eddfdbf2bedbf10b120c4e0760809431d60f559e12e`;
- manifest SHA-256:
  `43e63217930e18234ecae5bf810df5536ac5de5a965806a690ed68a1c0b772b9`;
- notebook size: `105,761` bytes.

Targeted validation passed, including source binding, stable seed, staged
training order, Pacer availability and solver compilation.

## Next gate

Run the source-bound NVARC candidate on the same four-task
gain/preservation panel. Promote it locally only if it has:

- at least one net-new exact output;
- zero exact losses against the NVARC control;
- unchanged attempt-1 semantics;
- all tasks terminal;
- no timeout.

No push, dev, scoring or upload is authorized by this document.
