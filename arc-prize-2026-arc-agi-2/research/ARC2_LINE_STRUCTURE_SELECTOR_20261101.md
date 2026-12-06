# ARC2 line-structure selector

Recorded:

- UTC: `2026-11-01T05:18:00Z`
- UTC+8: `2026-11-01T13:18:00+08:00`

Status: `inconclusive_existing_stress_no_trigger_transformed_runs_pending`

## Mechanism

The public candidate pool contains rare grids with far more complete
horizontal/vertical line structure than the selected attempt 1. The frozen
structural score is the sum of squared lengths of every nonzero contiguous row
or column run of length at least two.

The selector keeps attempt 1 fixed and changes attempt 2 only when some
shape-compatible grid in the complete A+B pool has at least `2x` the current
attempt-1 structural score.

## Public observation

The rule changed two public outputs and gained one exact output:

- gained `d59b0160_0`;
- no known output losses;
- `attempt_1` unchanged everywhere;
- `d59b0160_0` structural ratio `2.7012`;
- the selected `d59b0160_0` candidate is exact despite support `1` and KGMon
  rank far below the top two.

Replaying the same rule on the independent NVARC seed-0 pool also selects the
same exact output with no losses. This is encouraging mechanism replication
across candidate generators.

## Independent stress

The frozen rule was applied unchanged to:

- targeted seed X;
- targeted seed Y;
- three transformed pixel-stress seeds.

Across all five independent panels:

- zero known output losses;
- `attempt_1` unchanged;
- no structural trigger fired;
- no independent exact gain was recovered.

The panels do not contain a recoverable line-structure opportunity under their
current controls, so they do not establish transfer either way. Under the
pre-registered KPI, however, absence of any independent gain is a failure.

## Decision

Do not merge this selector into the finalist yet.

The existing stress panels had no structural trigger and are therefore
inconclusive. Two transformed versions of `d59b0160` were pre-registered with
new salts before their GPU runs. They must show that the structural rule can
recover the exact transformed target without replacing a correct attempt 2.

Prepared pair:

- `/root/arc2_artifacts/panels/arc2_line_d59_transform_pair/`;
- challenge SHA-256:
  `145e742053a4beb79823b0c716f79e25eb68ad14d502d73a7d34b0df3b0918b4`;
- solution SHA-256:
  `d3ecc20bd92eb1b8196e9a506c15de917d66a2ec21a6e47e66da856401d0b9fb`;
- two tasks / two test outputs;
- transformed before any GPU execution.

Artifacts:

- `src/arc2_line_structure_selector.py`;
- `src/audit_arc2_line_structure_selector.py`;
- `research/ARC2_LINE_STRUCTURE_SELECTOR_20261101.json`;
- `research/experiments/plans/arc2_line_structure_selector.json`.
