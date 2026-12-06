# ARC2 D4 holdout adapter training

Recorded:

- UTC: `2026-11-01T03:23:00Z`
- UTC+8: `2026-11-01T11:23:00+08:00`

Status: `training_verified_pilot_passed_confirmation_running`

## Training

- starting checkpoint: `models/qwen3_4b_grids15_sft139`;
- method: completion-only LoRA;
- rank: `256`;
- alpha: `32`;
- target modules: attention, MLP, embedding and LM head;
- dataset: 6,080 D4 rows from 760 tasks;
- held-out test-shaped task overlap: `0`;
- public-evaluation task overlap: `0`;
- optimiser steps: `2,000`;
- batch size: `1`;
- sequence limit: `8,192`;
- learning rate: `3e-5`;
- elapsed: `1,054.99s` (`17.58 min`);
- train loss: `0.049052906025201085`;
- peak allocated GPU memory: `12,142 MiB`.

## Artifact audit

- tensors: `506`;
- parameters: `528,564,224`;
- bytes: `1,057,197,744`;
- SHA-256:
  `2d4d09798c6f279db4d5f0e6e1c9019d38c36451b66d2dde7ac2fcf048fa6d82`;
- manifest SHA fields independently recomputed and matched;
- no training process remains;
- GPU returned to idle before evaluation.

Paths:

- adapter:
  `/root/arc2_artifacts/models/arc2_nabidnur_holdout760_d4_steps2000_rank256/adapter_model.safetensors`;
- manifest:
  `/root/arc2_artifacts/models/arc2_nabidnur_holdout760_d4_steps2000_rank256/manifest.json`;
- training log:
  `logs/arc2_nabidnur_holdout760_d4_train.log`.

## Current gate

The eight-task screening run passed:

- control `22.9167`;
- confident-novelty composite `35.4167`;
- gained `31f7f899_0`, lost `0`;
- one changed output and unchanged `attempt_1`;
- no timeout.

The pre-registered 24-task task-disjoint confirmation is now running.

Screening tasks and hashes are frozen in:

- `/root/arc2_artifacts/panels/arc2_sft_pilot8/panel_manifest.json`;
- challenge SHA-256:
  `1d0cfc77fd0e517ff2eb3243f4f88dc95a0a0df55dab4fd46e122e862bc2cb38`;
- solution SHA-256:
  `1de376b6fa4ff0a5c21a4f71d1d5856bdae6b00aecf8ef1b55dabe37278957e5`.

This is screening evidence only. It does not replace the 24-task gate.

No Kaggle API action, kernel push, dataset upload, dev run or scoring
submission was performed.
