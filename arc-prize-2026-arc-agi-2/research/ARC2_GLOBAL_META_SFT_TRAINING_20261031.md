# ARC2 global meta-SFT training pilot

Recorded: `2026-10-31T20:56:14Z`

Status: `rejected_after_matched_panel`

## Data

- source: public ARC-AGI-2 training tasks only;
- excluded: all 120 evaluation IDs and all 240 provided-test IDs;
- eligible tasks: 760;
- deterministic samples: 256;
- method: leave-one-demonstration-out, with the remaining demonstrations as
  context and the held-out pair as the completion target;
- token range: 60-5,598;
- dataset SHA-256:
  `4d2cfeb76def8e4a9570a897627929bf6121c4de41edd0be34f666e77b1b091d`;
- leakage intersections: zero for evaluation and provided-test.

## Training

- starting checkpoint:
  `models/qwen3_4b_grids15_sft139`;
- LoRA rank: 256;
- LoRA alpha: 32;
- target modules: attention, MLP, `embed_tokens`, `lm_head`;
- optimizer steps: 256;
- learning rate: `3e-5`;
- one GPU worker, no parallel training and no network;
- training loss: `0.07137`;
- elapsed: `143.47s`;
- GPU peak: `12,003 MiB`;
- adapter size: `1,057,197,744` bytes;
- adapter SHA-256:
  `bd15f75a5ddee436116a021e1a67d595ffb5bcdfef40674ee4ddf09034862ef5`.

Only the LoRA state dictionary was saved. No merged 4B checkpoint was created.

## Adapter-load smoke

The unchanged task-level TTT solver loaded all 506 adapter tensors and then
completed `28a6681f` A/B passes without shape/key errors or timeout. This
validates the artifact/load path, not its score effect.

## Current gate

The fixed eight-task panel is running:

```text
2b83f449  8e5c0c38  31f7f899  0934a4d8
28a6681f  dd6b8c4b  135a2760  1ae2feb7
```

Promotion requires at least one net exact output, zero output losses, no
timeouts, and unchanged control attempt 1.

No Kaggle API, kernel push, dev, dataset upload or scoring was performed.

## Final panel result

The panel completed without budget timeouts and with zero output losses, but
it produced no net-new exact output:

- control: `22.9167` percentage points on the eight-task panel;
- meta-SFT: `22.9167`;
- gained: none;
- lost: none;
- oracle coverage was not improved.

Decision: reject the global adapter for this cycle. Do not attach or deploy
the adapter, and do not request dev on this basis.

Artifact:
`research/ARC2_GLOBAL_META_SFT_PANEL_20261031.json`.
