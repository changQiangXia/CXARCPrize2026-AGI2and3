# ARC2 matched A/B schedule comparison

Recorded:

- UTC: `2026-11-02T13:20:00Z`
- UTC+8: `2026-11-02T21:20:00+08:00`

Status: `two_schedule_family_ab_smoke_passed`

## Fixed panel

The panel was fixed before either A/B run:

- `c7f57c3e`;
- `800d221b`.

Both use one RTX 4080 SUPER worker and execute Pass A then Pass B serially.
No GPU jobs overlapped.

## Candidate-generation results

| Schedule | Pass A time | Pass B time | A shards / samples | B shards / samples | `c7` A rank | `c7` B rank | `800d` A rank |
| --- | ---: | ---: | ---: | ---: | --- | --- | --- |
| Lux | `889.80 s` | `1040.74 s` | `14 / 17` | `16 / 24` | absent | 1 under all three rankers | 2 under all three rankers |
| Evgen | `931.90 s` | `885.57 s` | `16 / 20` | `14 / 19` | absent | 1 under all three rankers | 2 under all three rankers |

The Evgen A candidate set is a strict superset of the Lux A set on both tasks:

- `c7`: Evgen `9` unique, Lux `6`, overlap `6`;
- `800d`: Evgen `7` unique, Lux `5`, overlap `5`.

Lux contributes no unique A-pass grid on this panel.

## Selection results

For both schedule families:

- ordinary pooled pass-A-anchored selection: `2/2`;
- structural + strict cross-pass selection: `2/2`;
- gains/losses between selectors: none;
- attempt-1 changes: `0`;
- malformed grids/timeouts: `0`.

The decisive improvement is not a threshold. It is the independent Pass B
candidate-generation event that turns `c7f57c3e` from an A-pass miss into a
rank-one candidate under KGMon, full-probmul and augmentation-NLL.

## Decision

Use the Evgen structural sparse candidate as the primary dev arm because:

- its base has repeated scored evidence;
- its predecessor consensus/sparse package already completed remote dev;
- its A candidate pool was stronger on the matched panel;
- the finalizer includes the same expert layers used by the other leading
  candidates.

Keep the Lux expert composite as the high-upside secondary arm because it
exploits a different public schedule and passed parity on the same panel.

## Cross-expert key-three A/B result

A later matched Evgen A/B panel tested `3dc255db`, `4c7dc4dd`, and
`b5ca7ac4`:

- A `679.83 s`, 29 files;
- B `604.97 s`, 28 files;
- structural A+B: `0/3`;
- horizontal semantics: `1/3`, restoring `b5ca7ac4_0`;
- pixel high-quorum and secondary dual-metric gains did not transfer.

This moved the primary local arm from the aggressive cross-expert package to
the safe structural-semantic candidate:

`kaggle_kernels/candidate_arc2_evgen_structural_semantic/`.

The safe candidate keeps the Evgen A/B base, structural/consensus selection,
horizontal semantics, Astra and sparse experts, but removes synthetic pixel
repair.

## Artifacts

- Evgen A/B runner:
  `research/arc2_evgen_structural_smoke_ab2/run_summary.json`;
- Evgen finalizer replay:
  `research/ARC2_EVGEN_STRUCTURAL_SMOKE_AB2_20261102.json`;
- Lux A/B runner:
  `research/arc2_lux_structural_smoke2_run_ab/run_summary.json`;
- Lux structural replay:
  `research/ARC2_LUX_STRUCTURAL_SMOKE_AB_20261102.json`;
- Lux composite replay:
  `research/ARC2_LUX_EXPERT_COMPOSITE_SMOKE_AB_20261102.json`.
- cross-expert key-three run:
  `research/arc2_evgen_cross_experts_key3_ab_20261102/run_summary.json`;
- cross-expert key-three replay:
  `research/ARC2_EVGEN_CROSS_EXPERTS_KEY3_REPLAY_20261102.json`.

## Authorization

No dev push or scoring submission is authorized by this report.
