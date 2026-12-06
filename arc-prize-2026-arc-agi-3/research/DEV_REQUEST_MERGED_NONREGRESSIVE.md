# ARC3 Merged Nonregressive Matched Stage-0 Request

Recorded:

- UTC: `2026-10-25T14:46:00Z`
- UTC+8: `2026-10-25T22:46:00+08:00`

## Status

Local artifacts ready. All remote actions remain unauthorized.

Current validation: base and isolated Python suites pass `452/452`; merged,
safe, and v3 static validators pass.

## Requested matched pair

| Arm | Kernel | Profile |
|---|---|---|
| treatment | `intoxicatinglips/arc3-nonregressive-memory-composite-merged` | `merged` |
| control | `intoxicatinglips/arc3-nonregressive-v3-control` | `v3` |

Local notebook hashes:

- merged: `1c7a01612955104e732004fab461f8e1c492250d95d5baa7c80d495bc1296a55`
- control: `9189f8c25a3f423cc0e0d1e1d185f3166038e3e184e0526f489d6f57633550e3`

The control is the same-source memory-v3 arm corresponding to the scored
`30.23` reference. The treatment retains the safe controls and adds early
fork, prediction checks, deterministic epistemic tools, and the goal verifier.

## Scope

Stage-0 only:

- same `stable_screen` panel;
- one pass per arm;
- no competition submission;
- no polling loop;
- inspect both run directories locally with
  `src/arc3_nonregressive_stage0_gate.py`.

## Hard rejection conditions

- any `crashed/error/failed/exception` game state;
- invalid record;
- missing or mismatched profile status;
- circuit breaker triggered;
- missing merged staged-retry telemetry when a game reaches action 120;
- level-1 coverage regression;
- any game loses two levels.

Worker `COMPLETE` and aggregate score are not sufficient.

## V4 recurrence controls

- runtime/episodic atomic writes use per-path locks and unique temporary files;
- runtime status persistence is telemetry-only;
- concurrent write and simulated I/O failure tests pass;
- evaluation ingestion rejects crashed terminal states;
- Stage-0 has an explicit `all_game_states_clean` hard gate.

## Budget

This request consumes two dev runs. If Stage-0 passes, the eight-pass
noninferiority plan is a separate decision:

`research/experiments/plans/composite_merged_nonregression_8p.json`

The merge-attribution comparison against safe is also separate:

`research/experiments/plans/composite_merge_attribution_8p.json`

## Approval boundary

No kernel push or remote run may start until the user explicitly approves this
request.
