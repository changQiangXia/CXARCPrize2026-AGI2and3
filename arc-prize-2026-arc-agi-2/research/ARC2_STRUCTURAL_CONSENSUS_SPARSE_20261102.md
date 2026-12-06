# ARC2 structural / consensus / sparse candidate

Recorded:

- UTC: `2026-11-02T12:08:00Z`
- UTC+8: `2026-11-02T20:08:00+08:00`

Status: `local_candidate_static_verified_ab_c7_recovered`

External authorization: `none`

## Candidate

`kaggle_kernels/candidate_arc2_evgen_structural_sparse/`

Kernel:

`intoxicatinglips/arc2-evgen-structural-sparse`

The base remains the exact scored Evgen V21 dual-pass source. Attempt 1 is
always frozen to the pass-A KGMon top-1. Only attempt 2 changes:

1. On KGMon/probmul top-1 disagreement, keep the first distinct probmul
   candidate.
2. On top-1 agreement, choose the more structurally distinct of the KGMon and
   probmul runners-up.
3. Stack a third candidate only when the same grid appears in at least three of
   the four KGMon / augmentation-NLL top-two rankings, appears in the top two
   of both independent passes, is rank one in at least one ranking, is distinct
   from both current attempts, and has the current attempt-2 shape.
4. Preserve the exact-rule prefilter and attempt-2-only rule overlay.
5. Preserve the connector and 2x2 code-pack experts, both attempt-2-only and
   independently fail-open. Each expert mutates a staged copy and commits only
   after the full task sweep succeeds.
6. If the provisional two attempts are duplicates, repair attempt 2 with a
   distinct pass-A runner-up when one exists.

The candidate does not attach an adapter dataset or generate a `p3` pass. The
selector retains adapter-C compatibility, but that branch is dormant in this
package.

The selector recognizes all pass separators already present in the candidate
families: `.p2` for archived NVARC pools, `.b` for Lux, and `.second` for the
Evgen finalizer. The last tag was added after a line-by-line integration audit;
without it the online A/B pools would have been treated as one pass.

## Full-pool evidence

Frozen 120-task `NVARC-A` candidate pool:

| Selector | Task-normalized units | Delta | New exact outputs | Known losses |
| --- | ---: | ---: | --- | --- |
| KGMon top two | `31.8333` | - | - | - |
| Existing consensus gate | `32.8333` | `+1.0000` | `a6f40cea_0` | none |
| Structural runner-up | `33.8333` | `+1.0000` | `c7f57c3e_0` | none |
| Structural + 3-of-4 consensus | **`34.8333`** | **`+1.0000`** | `800d221b_0` | none |

The final selector changes 12 attempt-2 choices relative to the existing
consensus selector and solves 47 outputs on this fixed pool. Its paired task
bootstrap versus KGMon is:

- delta `+2.5` task units;
- 95% interval `[0.0, +5.8333]`;
- probability positive `0.95365`;
- three tasks gained, zero lost.

`800d221b_0` appears in three of four pass/metric top-two rankings and is rank
one in the secondary pass under both full-probmul and augmentation-NLL.
`c7f57c3e_0` is the probmul runner-up under top-1 agreement and is
structurally farther from attempt 1 than the KGMon runner-up.

## Independent panels

The selector was replayed on seven existing independent panels:

| Panel | Tasks | Outputs | KGMon | Existing consensus | New selector | Gains | Losses |
| --- | ---: | ---: | ---: | ---: | ---: | --- | --- |
| local TTT consensus | 3 | 3 | `2.0000` | `2.0000` | `2.0000` | none | none |
| rank-fusion stress | 8 | 6 | `2.6667` | `2.6667` | `2.6667` | none | none |
| pixel stress seed 1 | 4 | 5 | `1.0000` | `1.0000` | `1.0000` | none | none |
| pixel stress seed 2 | 4 | 4 | `1.0000` | `1.0000` | `1.0000` | none | none |
| pixel stress seed 3 | 4 | 1 | `0.0000` | `0.0000` | `0.0000` | none | none |
| targeted two-seed | 4 | 6 | `4.0000` | `4.0000` | `4.0000` | none | none |
| transformed support | 3 | 4 | `1.0000` | `1.0000` | `1.0000` | none | none |

Across these panels, the new selector changed two outputs and lost no known
exact output. This is nonregression evidence, not an independent positive-score
claim.

## Sparse experts

The base candidate retains three deterministic expert gains:

- `cbebaa4b_0`;
- `cbebaa4b_1`;
- `f560132c_1`.

On the corresponding full public replay, these are worth `+1.5` task-normalized
units, including task-level output weighting, with zero known losses. They
change only attempt 2 and fail open.

The selector and sparse gains occupy disjoint outputs, so the frozen local
composite reference is:

`34.8333 selector + 1.0 Astra + 1.5 sparse = 37.3333 / 120 = 31.1111%`.

Astra independently promotes `0934a4d8_0`; the sparse experts promote
`cbebaa4b_0`, `cbebaa4b_1`, and `f560132c_1`. These outputs are disjoint.

This is a local candidate-pool reference, not the expected hidden score.

## Claim boundary

The `34.8333` selector reference and `+1.5` sparse delta are measured on frozen
local candidate pools. They are not additive to the scored Evgen public result
without an end-to-end rerun, because the online four-L4 scheduler generates a
different candidate pool from the local one-GPU smoke.

The generic one-GPU smoke executed only the first candidate pass; it did not
materialize the `.p2` pass-B pool used by the frozen 120-task reference. The
first-pass `c7f57c3e` pool lacked the truth, so that specific gain is not yet
end-to-end reproduced. It is not evidence against the A+B selector, because
the cached winning candidate is the rank-one probmul candidate in pass B.

The corrected Evgen A/B smoke confirms that transfer:

- Pass A for `c7f57c3e` again lacked the truth;
- Pass B produced `c7f57c3e_0` at rank 1 under KGMon, full-probmul and
  augmentation-NLL;
- `800d221b_0` was rank 2 in Pass A under all three rankers;
- `800d221b` Pass B also contained the truth;
- Pass A `931.90 s`, Pass B `885.57 s`, total `1817.47 s` on one GPU;
- Pass A had 16 shards / 20 samples and Pass B had 14 shards / 19 samples;
- finalizer replay solved `2/2` tasks with zero changed outputs and zero
  attempt-1 changes.

The same `c7` recovery also occurred in the Lux A/B source, providing
cross-schedule candidate-generation evidence.

Artifact:

`research/ARC2_EVGEN_STRUCTURAL_SMOKE_AB2_20261102.json`.

## Single-GPU smoke

Three tasks, one RTX 4080 SUPER worker, serial execution:

- `821.49 s` total;
- `c7f57c3e`: 435.5 s, no truth in the first-pass 7-view pool; pass B was not
  generated by the generic runner;
- `f560132c`: 73.9 s;
- `cbebaa4b`: 285.3 s;
- no timeout or crash.

Finalizer replay on the frozen pool:

- existing consensus/structural neural output: `0/3` tasks;
- final sparse composite: `1.5/3` tasks (`50%`);
- exact promotions: `cbebaa4b_0`, `cbebaa4b_1`, `f560132c_1`;
- changed wrong outputs: `0`;
- attempt-1 changes: `0`;
- schema and grid checks pass.

Artifact:

`research/ARC2_STRUCTURAL_SPARSE_SMOKE3_REPLAY_20261102.json`.

## Validation

Current package hashes:

- notebook: `9e6ebb87d3db2db1585ffe292183ef5c174b245dea102af2de250bf32ac8e25e`;
- metadata: `bc75a93e8337eff75f2aee50f0b9422f0a84c51c70ad9ad1e9d086dbc4e11740`;
- manifest: `9f6ebbd1d1fc7e38c93fe91907dbe13920e6986073e6afcf5735475736f134d1`;
- selector: `2fb8970256ec8255a78bc33fe8ad925cc942beede54bc89645905e7ec7e3a71c`.

Static validation passes. Full regression in the Kaggle runtime environment is
`260 passed`.

Authorization:

- no kernel push;
- no remote dev;
- no scoring submission.
