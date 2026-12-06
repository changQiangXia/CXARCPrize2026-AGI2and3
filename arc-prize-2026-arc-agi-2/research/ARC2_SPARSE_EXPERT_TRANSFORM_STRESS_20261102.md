# ARC2 sparse-expert D4/color stress test

Recorded:

- UTC: `2026-11-02T05:36:00Z`
- UTC+8: `2026-11-02T13:36:00+08:00`

## Protocol

For each of 64 deterministic variants:

- apply one of the eight global D4 transforms;
- apply a random permutation of all ten colors;
- transform every demonstration and held-out grid consistently;
- rerun the task-agnostic experts without labels.

## Results

| Expert | Cases | Exact | Failures |
|---|---:|---:|---:|
| connector assembly (`cbebaa4b` both outputs) | 128 | **128** | 0 |
| 2x2 code-panel packing (`f560132c` output 1) | 64 | **64** | 0 |

Total: `192 / 192` exact.

## Failure found and fixed

The initial code-panel implementation passed only `4/16` transformed variants.
The cause was an implicit assumption that the code template and packing were
expressed in their original orientation.

The final rule:

1. tries all eight global D4 orientations over the complete task;
2. admits only orientations that uniquely reproduce every demonstration;
3. solves the test input in normalized coordinates;
4. inverse-transforms the prediction to the original orientation;
5. abstains if successful orientations disagree.

The connector expert already used a coordinate-free assembly rule and passed
without modification.

Machine artifact:

`research/ARC2_SPARSE_EXPERT_TRANSFORM_STRESS_20261102.json`.
