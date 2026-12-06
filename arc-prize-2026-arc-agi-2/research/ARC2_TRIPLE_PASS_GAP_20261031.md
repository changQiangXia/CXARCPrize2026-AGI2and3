# ARC2 triple-pass source gap audit

Recorded:

- UTC: `2026-10-31T08:26:16Z`
- UTC+8: `2026-10-31T16:26:16+08:00`

## Decision

The public `35.9%` triple-pass notebook does not reveal an unported model-math
change. Its two archived sources are byte-identical, and the local adaptive
candidate already contains its principal candidate-generation mechanisms.

Further ARC2 progress therefore requires either:

- a new independent candidate pass with measurable oracle recovery;
- a different candidate generator/model;
- a selector with materially higher precision than the current cross-pool
  consensus rules.

Porting the same code under another filename is not an admissible improvement.

## Source identity

The two locally archived notebook sources have the same SHA-256:

`23e255b21a34d4228d44e912db89c056b35428ae8170258e078cc02ce0d2d7b7`

- `research/kernels/mayank-triple-pass/arc-agi-2-triple-pass-nvarc-sota-35-9-lb.ipynb`
- `research/kernels/woguoat-triple-pass/arc2-nvarc-full-cost-sota-triple-pass.ipynb`

The local adaptive candidate has a different hash because it adds selection,
fallback, validation, and local-run integration:

`d009f9f4b23677521e784c92264f177b35e490d2fc3313975f61190291dbef57`

## Mechanism comparison

The public 35.9 notebook already includes:

- per-task LoRA TTT from the pretrained Qwen3-4B checkpoint;
- 128 training sequences and 16 evaluation augmentations;
- length-grouped DFS batches;
- dynamic task pacing from the calibrated cost model;
- pass A plus confidence-triggered pass B tail reruns;
- stable `crc32` augmentation-scoring seeds;
- confidence-triggered extra views;
- fail-open submission generation.

The local adaptive package retains those candidate-generation mechanics and
adds:

- pass-aware candidate splitting;
- rank fusion and gated selector variants;
- fallback coverage validation;
- robust grid completion;
- local serial execution and telemetry.

The model configuration is effectively unchanged. `ARC_MERGE_LORA` remains
disabled because merged bf16 weights can erode the task-specific TTT update;
this is not an omission of a validated public gain.

## What the headline score does and does not prove

Supported:

1. The public source reached `35.9` in one recorded public draw.
2. Its engineering changes improve reliability and throughput.
3. The current adaptive package already carries those same engineering changes.

Not supported:

1. `35.9` is a stable expected score.
2. Re-pushing the same notebook will reproduce it.
3. The current low public score is explained by an unported source cell.
4. More selector tuning can substitute for missing candidate coverage.

## Consequence

The next experiment must measure a new candidate-generation event:

- raw oracle coverage before selection;
- task units and exact outputs after selection;
- correct-output losses;
- candidate rank and support;
- runtime and timeout behavior.

The active local test is the transformed two-seed support panel:

- three task-wide color+D4 transformed evaluation tasks;
- four transformed outputs;
- two serial, independent TTT seed runs;
- no Kaggle API activity.

Its result must be interpreted only as a mechanism check. A positive panel does
not authorize dev; a negative panel kills this directional support mechanism.

## Evidence

- `research/kernels/mayank-triple-pass/arc-agi-2-triple-pass-nvarc-sota-35-9-lb.ipynb`
- `research/kernels/woguoat-triple-pass/arc2-nvarc-full-cost-sota-triple-pass.ipynb`
- `kaggle_kernels/candidate_nvarc_adaptive/`
- `research/RESEARCH_BRIEF.md`
- `research/experiments/plans/arc2_transformed_support_panel.json`
