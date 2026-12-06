# ARC2 Lux half-cost structural challenger

Recorded:

- UTC: `2026-11-02T12:15:00Z`
- UTC+8: `2026-11-02T20:15:00+08:00`

Status: `local_ab_smoke_passed_2_of_2`

## Why this arm exists

The Lux public source runs two independent half-cost NVARC passes:

- 64 TTT sequences;
- 8 decoded views;
- independent A/B LoRA, augmentation and scoring seeds;
- pooled candidate selection.

The public notebook reports its own five identical-source reruns at
`29.7 / 31.8 / 26.9 / 32.2 / 31.4`, and longer runtime submissions at `33.89`
and `35.97`. Those are source-reported single observations with high variance,
not a local CV estimate.

This arm tests a different resource curve from the Evgen full-cost scored base:
it may cover more tasks but produce fewer views per task.

## Candidate

`kaggle_kernels/candidate_arc2_lux_structural/`

Kernel:

`intoxicatinglips/arc2-lux-structural`

Treatment:

- exact Lux A/B scheduling and model math;
- attempt 1 pinned to pass-A KGMon top-1;
- duplicate attempt slots repaired from the pass-A runner-up;
- structural runner-up selection across A/B;
- strict three-of-four pass/metric top-two consensus stack with top-two
  support in both passes and at least one rank-one appearance;
- no adapter, exact-rule, connector, code-pack, or Astra overlays.

The selector evidence is the same frozen pool audit used by the Evgen
structural arm: `34.8333` task-normalized units on the local pool, two new
outputs, zero known losses. Seven independent panels are zero-loss. This
selector evidence does not establish Lux end-to-end parity.

## Artifact

- notebook `72,093` bytes;
- notebook SHA-256
  `c15de1e6330536f0e6ca87107c516fa4212b7987d8d0c0cc1a50dcdb92ad8014`;
- metadata SHA-256
  `e12cfcad59a96aa9d8281657eac5b284d54ceab11de4cbaff3f3dd78b76ffa16`;
- manifest SHA-256
  `c7328f94f20f98a867d3b7c2a347fb078c9a54c633bf508078d9e244d05744e3`;
- source notebook SHA-256
  `4886c34bfbf38ca8e919b66e83d4b05b3d1844c1bcf15187e79a729365d46a61`.

Static validation and local materialization/patching pass. No kernel push,
remote dev, or scoring has been authorized.

## Local A/B smoke

Pass A completed both selected tasks on one RTX 4080 SUPER:

- `c7f57c3e`: `388.0 s`; truth absent from the 8-view A pool;
- `800d221b`: `476.4 s`; truth rank 2 under KGMon, full-probmul and
  augmentation-NLL, so the ordinary top-two selector already solves it;
- Pass A total: about `16.2 min`.

Pass B is running with seeds `137 / 17 / 29 / +7`. The decisive question is
whether it supplies the `c7f57c3e` truth outside the A pool. No result is claimed
until the B pool and matched replay are complete.

B-pass `c7f57c3e` result:

- truth absent from Pass A;
- truth rank 1 under KGMon, full-probmul and augmentation-NLL in Pass B;
- truth remains rank 1 in the pooled A+B candidate set.

This is the first end-to-end local reproduction of the `c7f57c3e` opportunity:
the second independent seed pool, not a likelihood threshold, generated the
missing exact candidate.

## Completed A/B smoke

- Pass A: `889.80 s`, 14 candidate shards / 17 samples;
- Pass B: `1040.74 s`, 16 candidate shards / 24 samples;
- total: `1930.54 s` (`32.18 min`) on one RTX 4080 SUPER;
- `c7f57c3e`: absent in A, rank-1 in B and rank-1 in pooled A+B;
- `800d221b`: rank-2 in A and retained in pooled A+B;
- ordinary and structural selectors both score `2/2` tasks;
- attempt-1 changes `0`;
- no gains or losses relative to ordinary pooled selection.

This validates half-cost A/B generation and finalizer parity on a targeted
two-task panel. It does not estimate full-pool or hidden score.

Matched replay:

`research/ARC2_LUX_STRUCTURAL_SMOKE_AB_20261102.json`.

## Promotion condition

Promote this arm ahead of the Evgen structural finalist only if:

- a local panel or remote dev shows end-to-end parity;
- attempt 1 is unchanged on all outputs;
- the A/B pool exists and is consumed;
- there is no timeout or malformed output;
- it beats or matches the Evgen arm on a matched panel.

Without those checks it remains a schedule challenger only.
