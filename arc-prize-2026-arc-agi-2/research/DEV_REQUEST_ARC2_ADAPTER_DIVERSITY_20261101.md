# ARC2 Adapter Diversity Astra dev request

Recorded:

- UTC: `2026-11-01T02:20:00Z`
- UTC+8: `2026-11-01T10:20:00+08:00`

Status: `confirmation_passed_waiting_explicit_user_dev_approval`

## Candidate

- kernel:
  `intoxicatinglips/arc2-adapter-diversity-astra`;
- local source:
  `kaggle_kernels/candidate_arc2_adapter_diversity_astra/`;
- control:
  exact `31.94` Woguoat triple-pass source;
- adapter dataset:
  `intoxicatinglips/arc2-nabidnur-sft-rot4-r256`;
- adapter SHA-256:
  `e975ff4847fba125b210546ea9090d4466fabab22828dc108eb37b49ac3b8546`;
- notebook SHA-256:
  `98ad76eca297a3e5a3dc7951150cf3b15789ce688142a571bd9b2cf3143a0b16`;
- static validator: 28/28 checks pass;
- full local regression: `142 passed`.

## Changed behavior

1. base checkpoint runs the A main pass;
2. established base-seed B tails remain for ordinary low-confidence tasks;
3. adapter C tails run only for confident-but-contested tasks;
4. base A+B attempt 1 is frozen;
5. adapter C can fill attempt 2 only when base top-1 has at least 75% view
   support and the adapter grid is absent from the full base pool;
6. Astra remains last, attempt-2-only and fail-open.

## Local evidence

Eight-task pilot:

| Arm | Score |
| --- | ---: |
| base | `22.9167` |
| composite | `35.4167` |

One gain (`31f7f899_0`), no selected or oracle loss, one attempted-2 change.

The independent 16-task panel passed against a frozen control pool:

- control: `31.25`;
- composite: `37.50`;
- independent gain: `8f3a5a89_0`;
- losses: none;
- changed outputs: one;
- no timeout and valid schema.

`31f7f899_0` is the separate eight-task pilot gain. Completed report:

`research/ARC2_ADAPTER_CONFIDENT_NOVELTY_EVAL16_20261101.json`.

## Proposed dev

One private commit run:

- three configured tasks:
  `31f7f899,8f3a5a89,6e453dd6`;
- pinned offline BYOD image;
- attached Qwen model and private adapter dataset;
- no public-test task dispatch in solver logic;
- no scoring submission.

This panel is chosen to exercise both C-pass gains and preservation of a base
solved task.

## Pass criteria

- terminal `COMPLETE`;
- adapter reports 506 loaded tensors;
- `31f7f899_0` and `8f3a5a89_0` are exact in the final attempts;
- `6e453dd6_0` remains solved;
- `attempt_1` remains equal to the base A+B selection;
- `selection_diagnostics.json` reports adapter filling for both gain cases;
- Astra is `ok` or explicitly fail-open;
- complete 120-task / 172-output schema;
- no traceback, OOM, mount failure or timeout;
- no competition submit call.

Any queue retry requires new user approval.

## Approval phrase

`批准 ARC2 Adapter Diversity Astra dev，1 pass，不 scoring`
