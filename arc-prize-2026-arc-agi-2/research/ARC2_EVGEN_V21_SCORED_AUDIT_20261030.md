# ARC2 Evgen V21 scored exact-source audit

Recorded:

- UTC: `2026-10-30T11:46:15Z`
- UTC+8: `2026-10-30T19:46:15+08:00`

## Decision

The repository now contains two distinct ARC2 options:

1. conservative local treatment:
   `candidate_arc2_astra_expert`;
2. stronger public finalist:
   `candidate_arc2_evgen_v21_scored`.

The second package preserves every notebook cell source from the audited and
scored public V21 notebook. Only package metadata, the private kernel identity, README, and
manifest differ. No model, selection, scheduling, or expert code was edited.

V22 has the same 20 cell sources but no public score. It is not the canonical
source of the 32.64 claim.

Neither package is authorized for push, remote dev, or scoring.

## Source and observed evidence

Public source:

- kernel: `evgendvorkin/arc-2-2026-4-4-local-boyko-nvarc`;
- scored baseline version: `20`, 15 cells, dual-pass neural pipeline without
  the Astra modules, public score `32.64`;
- source version: `21`;
- source notebook SHA-256:
  `c8e0c2d3a44a958e6fcce61b17ec29dfdc5f76896b981898e6175e383b6659e2`;
- exact version score checked during audit: `32.64`;
- source-reported V17-V20 successful runs: `4`;
- source-reported public range: `31.81-32.64`;
- source-reported mean: `32.12`.

These are observed public-version scores, not a controlled repeated-seed
estimate and not a hidden-score guarantee.

V21 adds the three Astra expert modules to the v20 neural pipeline and also
scores `32.64`. Therefore the public evidence does **not** isolate a positive
score contribution from the expert. The expert's positive evidence is the
separate local 120-task paired audit (`+0.833`, zero losses) and two-seed
replication.

Mechanisms retained exactly:

- Qwen3-4B BF16 checkpoint;
- 64 TTT augmentations and eight DFS views;
- Pass A plus opportunistic Pass B with independent seeds;
- cheap-first scheduling and pooled neural selection;
- private D4 context-completion expert after neural selection;
- `attempt_1` always preserved;
- expert changes only `attempt_2`;
- expert integration failure reverts to the unchanged neural submission.

## Local package

- candidate:
  `kaggle_kernels/candidate_arc2_evgen_v21_scored/`;
- proposed private kernel:
  `intoxicatinglips/arc2-evgen-v21-scored`;
- packaged notebook SHA-256:
  `47b4c4705bae7a9ea7614421dadac32627b08f426878df32703e1bb35b810ade`;
- validator: all checks pass;
- embedded modules and finalizer compile;
- current project tests: `27 passed`.

The validator proves:

- all cell sources are byte-exact with the scored public v21 notebook;
- the correct competition is attached;
- the package is private, GPU-enabled, internet-disabled, and uses `NvidiaL4`;
- public model, dataset, and kernel sources are attached;
- the commit branch is the four-task debug panel;
- commit and hidden budgets match the public contract;
- `attempt_1` is preserved;
- expert integration is fail-open;
- no direct competition-submit call or credential marker is present;
- all authorization flags are closed.

## Runtime boundary

- non-rerun commit/dev budget: 75 minutes total;
- competition rerun budget: 12 hours minus a 15-minute write buffer;
- public source papermill duration in its recorded four-task run:
  approximately 37 minutes;
- this candidate would consume a significant portion of the currently
  reported two-hour Kaggle allowance if run as dev.

No local four-task run was claimed: the package depends on the exact public
Boyko BF16 model and its matching wheel/source chain. The server currently has
the `qwen3_4b_grids15_sft139` checkpoint, which is not the same artifact.

## Candidate comparison

| Candidate | Base | Local evidence | Public evidence | Main risk |
|---|---|---|---|---|
| `candidate_arc2_astra_expert` | old incumbent submission, public `29.03` | +0.833 point on 120 tasks; two public seeds replicated; zero output losses | treatment source scored `32.64`, but only the CPU expert was transplanted | stale base misses the V22 dual-pass architecture |
| `candidate_arc2_evgen_v21_scored` | exact public V21 | static exact-source package plus module/finalizer compile checks | v21 scored `32.64`; V17-V20 range `31.81-32.64`, mean `32.12` | public-source variance; exact runtime not locally reproduced |

## Recommendation

Koushik v1 is now the first dev choice because its scored `33.89` is inside the
current top-5% snapshot cutoff, while v21 `32.64` is outside it. V21 remains the
exact-source rollback.

Any dev run still requires a new, explicit approval statement. No retry is
automatic.
