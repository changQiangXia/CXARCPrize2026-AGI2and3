# ARC2 Koushik object-union cheap-first scheduler

Recorded:

- UTC: `2026-11-02T02:14:08Z`
- UTC+8: `2026-11-02T10:14:08+08:00`

Status: `built_and_static_validated_not_remote_tested`

## Candidate

- path:
  `kaggle_kernels/candidate_arc2_koushik_object_union_scheduled/`
- kernel:
  `intoxicatinglips/arc2-koushik-object-union-scheduled`
- notebook: `923,668` bytes
- notebook SHA-256:
  `cbd5010ec0edb62d16876f0b370baf105e19e9b24b4ed521dbf3bd38875333ab`
- metadata SHA-256:
  `3e4353063e981ce57520ee2cb068aa033cc4ad49bffe77173caacf763060aaa2`
- manifest SHA-256:
  `d60097b23cc40097778a96615c837486de6ed0dfbd1c0a8dc99e38d7bdc9c2f2`

The candidate is built from the full Koushik/Astra/V23/exact-rule/object-union
stable-seed finalist. The only treatment is deterministic cheap-first ordering
of visible tasks by total grid area. Model, TTT, Astra, structural V23,
exact-rule/object-remap union, rule skip, scoring seed, attempt-1 freeze and
fail-open behavior are unchanged.

All 21 static validator checks pass, including:

- both intentional non-rerun dev allowlists preserved exactly;
- no task-ID dispatch outside those dev-only guards;
- stable CRC32 scoring seed retained;
- attempt-1 guard retained;
- generated notebook matches its builder and hashes.

## Cost-proxy evidence

Visible grid area is only a moderate runtime proxy:

| Local panel | Tasks | Pearson | Spearman |
|---|---:|---:|---:|
| NVARC confirmation panel | 18 | 0.736 | 0.571 |
| staged-LOO eight-task panel | 8 | 0.740 | 0.691 |

Both panels are selected rather than uniformly random, so this is directional
evidence, not a calibrated runtime model.

Using visible area as a deterministic scheduling-cost proxy on the 240 provided
test challenges with four workers gives:

| Policy | Mean completion | Makespan |
|---|---:|---:|
| task-ID order | 39,456.7 | 80,032 |
| cheap-first | 22,823.7 | **80,758** |
| largest-first | 57,059.1 | **78,604** |

Cheap-first lowers mean completion by `42.2%` but increases makespan by `0.9%`.
At the task-ID makespan, cheap-first completes `239/240` tasks (`99.58%`).
Largest-first has a marginally better makespan but delays the average task by
`44.6%`, which is undesirable for score retention if the hidden run is
truncated.

Only `1/240` task positions remain identical between task-ID and cheap-first
orders (`0.42%`), so this is a substantive scheduling change even though the
code diff is small.

## Decision boundary

The candidate is locally complete, but scheduling has no demonstrated score
gain. It is rational insurance against wall-clock truncation, not a score
claim. Do not request a single-arm dev as evidence of score improvement.
If tested remotely, use a matched stable-seed control and scheduled treatment
with the same one-pass configuration.

No kernel push, remote dev, dataset upload or scoring was performed. Explicit
user approval is required before any remote action.
