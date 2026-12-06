# ARC2 global meta-SFT pilot plan

Recorded: `2026-10-31T15:32:00Z`

Status: `prepared_not_started`

## Why

Local failure anatomy shows that most remaining errors have no exact candidate
in the base pool. Selection changes cannot recover 111/127 misses. The next
legitimate generator-side option, after extra views, is a small global
adaptation of the existing pretrained Qwen3-4B checkpoint.

This is not foundation-model pretraining. It starts from the pinned
`qwen3_4b_grids15_sft139` checkpoint and uses LoRA SFT only.

## Data split

Exclude:

- all 120 public-evaluation task IDs;
- all 240 provided-test task IDs.

Use the remaining public training tasks only. Build leave-one-demonstration-out
samples so the model must use earlier demonstrations as context and predict a
held-out pair. Require at least two demonstrations per task.

## Training pilot

- LoRA from the existing checkpoint;
- the checkpoint's reduced ARC tokenizer/formatter;
- maximum sequence length `8192`;
- serial one-GPU training only;
- target-modules limited to attention and MLP projections;
- short fixed step budget, no broad hyperparameter search;
- save one exported adapter/merged checkpoint and exact data manifest.

Initial cap: 30 minutes of training or 300 optimizer steps, whichever comes
first.

## Evaluation

Use a fixed eight-task public-evaluation panel with:

- same per-task TTT seeds, LoRA rank, DFS and view count as the control;
- paired control/treatment outputs;
- at least one net exact output;
- zero lost incumbent outputs;
- no timeout expansion.

If the pilot fails, discard the checkpoint and do not tune the same data for a
second round.

## Kill criteria

- no exact candidate gain on the fixed panel;
- any incumbent output loss;
- missing or malformed submission rows;
- training instability, OOM, timeout, or checkpoint export failure;
- any need to use evaluation/test labels outside the fixed audit.

No dev request follows from this plan. A passed pilot would only justify a
larger task-disjoint evaluation.
