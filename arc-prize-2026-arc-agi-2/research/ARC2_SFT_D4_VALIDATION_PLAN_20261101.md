# ARC2 SFT and D4 confirmation plan

Recorded:

- UTC: `2026-11-01T01:14:00Z`
- UTC+8: `2026-11-01T09:14:00+08:00`

Status: `registered_control_panel_running`

## Public evidence

The public write-up
`Tried fine-tuning NVARC on new synthetic ARC tasks` reports that broad global
fine-tuning can improve unseen generated rules while failing to transfer to
ARC-AGI-2:

- a 342K-example LoRA improved generated-rule outputs from 83 to 106/372;
- its end-to-end leaderboard score was `29.17` versus `30.83` for the base;
- byte-identical reruns of the Qwen TTT family differed by about `+/-2-4`
  leaderboard points.

Therefore, a single eight-task gain is not sufficient. The next adapter must
pass a fixed, task-disjoint, scored-test-shaped panel before any remote action.

## Data-augmentation gap

The public corpus contains 128 views per task:

- eight D4 geometries;
- 16 colour permutations per geometry.

The first local pilot selected views `0,32,64,96`, which are four rotations
only. It omitted every transpose/reflection geometry even though per-task TTT
uses all eight D4 views.

The corrected subset uses one colour-permutation slot for every geometry:

```text
0,16,32,48,64,80,96,112
```

This changes data coverage while keeping the same 2,000 optimisation steps as
the first adapter pilot.

## Task-disjoint test-shaped corpus

The 240 scored-test-shaped public challenge IDs are removed from global
adapter training:

| Item | Count |
| --- | ---: |
| Training tasks | 760 |
| Held-out test-shaped tasks | 240 |
| Held-out test outputs | 259 |
| D4 SFT rows | 6,080 |
| Held-out task leakage into training | 0 |
| Public-evaluation task leakage into training | 0 |

The held-out split is built at:

- `research/arc2_nabidnur_sft_holdout240_d4/train_subset.jsonl`;
- `research/arc2_nabidnur_sft_holdout240_d4/heldout240.json`;
- `research/arc2_nabidnur_sft_holdout240_d4/dataset_manifest.json`.

Dataset SHA-256:
`5c160459e8eeb840a85e2ae4a2e96d11afba66a6d779646a110528672402de94`.

## Fixed confirmation panel

Before adapter training, 24 tasks were selected from the held-out 240 using
challenge geometry only:

- output-count distribution matched to the scored test;
- deterministic stratified sample across scored-test input-area quartiles;
- answers were not used for selection.

The fixed panel has 24 tasks, 27 test outputs, and manifest:

- `research/arc2_nabidnur_sft_confirmation24/panel_manifest.json`;
- challenge SHA-256:
  `a12125f80968a69156961c274ed4a49b67feb89ad924250744efeed62cf50d37`;
- solution SHA-256:
  `33288dbae331f91b785d441e46ca4dc561e396e7fca6955ea513acd415f14678`.

## Promotion gate

The adapter advances only if at least one of two pre-fixed merge arms has:

1. at least one new exact panel output;
2. zero incumbent solved-output losses;
3. control `attempt_1` byte-identical;
4. all 24 tasks completed for both arms;
5. no control or treatment timeout;
6. the adapter hash and training manifest preserved.

The two arms are:

- **safe merge**: hold control attempts and use only a shape-compatible adapter
  alternative for `attempt_2`;
- **confident novelty diversity**: when control top-1 appears in at least 75%
  of its view files, use the best adapter grid that is absent from the entire
  control pool and has a compatible shape as `attempt_2`.

The second arm was selected from the exploratory eight-task panel before the
24-task holdout inference. On that pilot it changed five outputs, recovered
`31f7f899_0`, and lost no solved output. It remains post-hoc until the
independent 24-task panel finishes.

The plan is registered in:

- `research/experiments/plans/arc2_nabidnur_holdout_sft.json`;
- `research/experiments/arc2_plan.json`
  (`H_NABIDNUR_HOLDOUT_SFT`).

## Current evidence boundary

The earlier rotation-only adapter panel is still running. Intermediate
inspection found a real generation change: `31f7f899_0` is absent from the
control candidate pool but present in the adapter pool. It is not consistently
inside the selected top two, so this is candidate-generation evidence, not a
promotion claim.

No Kaggle API action, kernel push, remote dev, dataset upload or scoring
submission was performed.

## Immediate independent confirmation

Because the first adapter was trained only on public training tasks, the
remaining public-evaluation tasks are already task-disjoint. A separate
16-task test-matched panel was fixed before inference:

- tasks: 16;
- test outputs: 18;
- pilot overlap: 0;
- challenge SHA-256:
  `5bb7dcfc564958a435fda7067241d441f45fcd8a58ef3284f5b3c60d6506b192`;
- solution SHA-256:
  `53c0417fb35f19cfb42b2c0f09766481dff5717d33e1d0b25287b4e43f485522`.

This panel reuses the already completed control candidate pool and therefore
requires only one new adapter inference arm. It is the fastest independent test
of the confident-slot novelty selector; it does not replace the later
test-shaped D4 confirmation.
