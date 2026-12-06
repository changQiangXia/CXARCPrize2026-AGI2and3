# ARC2 near-miss DFS reopening plan

Recorded:

- UTC: `2026-11-01T03:27:00Z`
- UTC+8: `2026-11-01T11:27:00+08:00`

Status: `prepared_not_started`

## Observation

Several remaining public-evaluation failures have a candidate with only one or
two wrong cells, but the exact grid is absent from the complete 16-view pool:

| Output | Best candidate pixel difference |
| --- | ---: |
| `28a6681f_0` | `2` |
| `2b83f449_0` | `1` |
| `7ed72f31_1` | `1` |
| `8e5c0c38_0` | `2` |
| `faa9f03d_0` | `2` |

The errors concentrate at line/shape boundaries and intersections. They are
not evidence that the task rule is wholly unavailable.

## Hypothesis

A bounded, targeted DFS with a lower cumulative-probability threshold can add
the missing one- or two-cell alternatives while retaining the current
high-confidence top candidate. The alternative may change only
`attempt_2`, and only when it is absent from the current full pool and has a
matching output shape.

## Test design

- fixed targeted panel:
  `/root/arc2_artifacts/panels/arc2_nearmiss5/panel_manifest.json`;
- challenge SHA-256:
  `80578d2dbba25c6d16d7445559b88fbde2e8864d626c42105f705f92be45d56f`;
- solution SHA-256:
  `3f8150d92ac79856d41d8036653058ed0d36cce32e3aaee033ad8710bafb99d9`;
- five targeted tasks, eight test outputs;
- tasks: the five outputs above;
- same checkpoint, task TTT, train augments and 16 geometrical views;
- single GPU worker;
- control: existing cached candidate pools;
- treatment: only the DFS acceptance threshold lowered from `0.20` to
  `0.10`;
- no change to TTT seeds, training steps, view count or final selector;
- labels are applied only after candidates are frozen.

## Promotion gate

- at least one exact grid appears outside the cached control pool;
- zero control solved outputs lost;
- all generated grids are valid and shape-compatible where overlaid;
- added candidates can be restricted to `attempt_2`;
- extra DFS wall time remains inside the hidden-run budget.

## Kill

Reject if no exact candidate appears, if gains are only near misses, if the
added runtime threatens task coverage, or if the mechanism requires widening
the threshold again on the same panel.

No Kaggle API action, kernel push, dataset upload, dev run or scoring
submission is authorized by this plan.
