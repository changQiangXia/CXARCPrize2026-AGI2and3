# ARC2 rank-3 cross-pool near-miss rescue

Recorded:

- UTC: `2026-11-01T07:27:00Z`
- UTC+8: `2026-11-01T15:27:00+08:00`

Status: `shadow_component_fixed_task_gain_public_no_loss`

## Rule

Use only candidates that are simultaneously:

1. rank 3 in the frozen base A+B pool;
2. rank 3 (or another rank within the fixed top-3 window) in adapter C;
3. shape-compatible with `attempt_1`;
4. within `10%` pixel difference of `attempt_1`;
5. supported at least `3` times in base and `2` times in adapter;
6. under a low base/adapter top1-support ratio gate.

The candidate may fill `attempt_2`; `attempt_1` is never changed.

## Evidence

### D4 confirmation partial

On the completed D4 confirmation outputs, the rule selected exactly
`3e980e27_0`:

- base rank `3`, support `3`;
- adapter rank `3`, support `2`;
- attempt1 hamming `0.0473`;
- control `21.5` -> treated `22.5`;
- gain `3e980e27_0`, losses `0`.

This is a real heldout task gain, but the full 24-task treatment is still
running.

### Public and independent panels

| Panel | Delta | Gains | Losses | Changed |
| --- | ---: | --- | --- | ---: |
| public seed0 proxy | `0.000` | none | none | some |
| public seed1 proxy | `0.000` | none | none | some |
| pilot8 | `0.000` | none | none | 0 |
| eval16 | `0.000` | none | none | 0 |

The rule is non-regressive on all tested panels, but it has only one observed
exact gain and needs the completed D4 panel plus the adapter-tail panel before
promotion.

## Decision

Keep as a shadow component. Do not change the finalist or submit until the
full D4 treatment and an independent adapter-tail confirmation pass.

Artifacts:

- `src/arc2_rank3_near_miss_selector.py`;
- `src/audit_arc2_rank3_near_miss.py`;
- `/root/arc2_artifacts/reports/ARC2_RANK3_NEAR_MISS_D4_PARTIAL_20261101.json`.

No Kaggle API action, kernel push, dev run, dataset upload, or scoring
submission was performed.
