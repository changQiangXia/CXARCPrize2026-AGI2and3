# ARC3 memory-tree modality fallback

Recorded:

- UTC: `2026-10-30T14:04:43Z`
- UTC+8: `2026-10-30T22:04:43+08:00`

## Purpose

This is a conservative fallback beside the higher-upside AGI Boys v83
challenger. It keeps the existing memory-v3 tree finalist notebook and changes
only three cells:

1. title/identity;
2. the embedded tree module;
3. its activation cell.

The two runtime gates are:

- abstain when the last action is `MOUSE` and the state is a no-op/repeat;
- when the safe top-one is `SPACE` and the safe top-two is non-`SPACE`,
  display the non-`SPACE` candidate first.

The candidate set remains unchanged by construction. The module and tree
model are the same v4 model used by the old finalist.

## Validation

- control: `arc3_tree_direction_advisor`, notebook
  `4a6c7d979262b62ac31961d7cd2399aa6fbb5658f49c9ffb5bd3f87cc8f6699a`;
- fallback: `arc3_tree_direction_advisor_modality`;
- fallback notebook SHA-256:
  `ebad588896de0fd82f22b29c898ad41149b9b09a0a08a3ae32c5a80da225d1da`;
- changed cells: `[0, 26, 27]` exactly;
- new module SHA-256:
  `120677e8fd4b8869336c959612a0999f8f1bd0e8b1627bccc5b56dca45eeab3c`;
- model SHA-256:
  `da2f8c8b2c74b84b9defdcc20541a531cf0999cb9d81fe0708b9e96570445762`;
- package validator: all checks pass;
- generic ToolAgent wrapper runtime: pass with fail-open;
- full project test suite: `687 passed, 6 subtests passed`.

The `SPACE` reorder has zero-loss OOF/no-op/dense observations, but its dense
permutation signal is not statistically decisive (`p≈0.662`), so this remains
a fallback candidate rather than a claimed score improvement.

## Existing H84 event replay

The existing 22-trigger H84 batch-boundary replay was re-audited under the
modality gate:

| Cohort | Triggers | Actual next action changed | Top-two matched actual |
|---|---:|---:|---:|
| MOUSE-last | 14 | 9 | 0 |
| control/RESET-last | 8 | 7 | 3 |

The MOUSE-last cohort contains all zero top-two matches and is therefore
abstained. The remaining control/RESET cohort preserves `8` activation
opportunities and `7` changed boards. This is a trigger-domain safety result,
not complete-game score evidence.

No kernel push, dev run, or scoring submission was performed.
