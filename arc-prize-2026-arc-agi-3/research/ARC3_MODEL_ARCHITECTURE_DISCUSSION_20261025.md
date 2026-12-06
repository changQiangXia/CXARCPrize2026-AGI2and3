# ARC-AGI-3 Model Architecture Discussion

Recorded:

- UTC: `2026-10-25T02:46:48Z`
- UTC+8: `2026-10-25T10:46:48+08:00`

Scope: model-improvement ideas for the local ARC-AGI-3 work, especially
residual modeling, rotary position encoding, and input/output heads. This
document records a design discussion; it does not authorize training, a remote
dev run, a kernel push, or a competition submission.

## User decisions

- Model-improvement points 1 through 5 are accepted as useful directions.
- Point 6, reinforcement learning, is now an internal research direction. The
  user will not provide further hints on it; the agent will continue thinking
  about it independently.
- RL remains constrained by the existing project boundary: do not train a
  foundation model from scratch. Feasible adaptation from an existing
  checkpoint, a small auxiliary head, and non-parallel local training remain
  eligible where the evaluation gates are satisfied.

## Architecture priority

The selected priority order is:

```text
residual policy/value correction
  > axial/relative 2D RoPE
  > lightweight input adapter
  > compact task-specific output heads
  > direct input/output-head fine-tuning of the 27B serving model
```

These ideas are intended for a small auxiliary spatial/executive model. They do
not justify changing the scored 27B serving architecture without an exact
deployable checkpoint and a merge/serve path.

## Residual modeling

Ordinary Transformer residual connections are already present in Qwen and are
not a new performance lever. The useful form of "residual" is a learned
correction over a strong deterministic/pretrained prior:

```text
corrected_value_or_logits = base_value_or_logits + alpha * learned_residual
```

The residual branch should start near zero or with a small gate, so adding it
cannot immediately destroy the baseline policy. Candidate residual targets are:

- residual action/operator logits over production heuristics;
- a correction to expected level-completion value;
- sparse board-change prediction (`delta_grid`) rather than full-board
  reconstruction;
- object-level translation or local animation deltas.

Sparse residual transition modeling is preferred because ARC actions usually
change a small part of the board. It has lower output capacity than reconstructing
all 64x64 cells and should expose HUD-only changes separately from progress.

## Two-dimensional RoPE

Two-dimensional position information is a plausible improvement for an
attention-based spatial policy, but not automatically for every model:

- use axial 2D RoPE, or coordinates relative to the controlled object/target,
  instead of flattening the board and applying a purely one-dimensional
  position encoding;
- preserve both absolute position where relevant and object-relative position,
  because translation invariance and exact click coordinates are both useful;
- a convolutional encoder already has local translation equivariance and does
  not need RoPE merely for completeness;
- test RoPE as an isolated ablation against no positional encoding, ordinary 1D
  RoPE, and relative-position bias on the same game-disjoint split.

Changing RoPE in the existing 27B runtime is not a low-cost inference trick:
the scored stack already has position/RoPE behavior fused into its attention
path, and a changed architecture would require matching retraining and serving
support.

## Input adapter

The preferred input-side adaptation is a small task-specific connector rather
than fine-tuning a large vocabulary embedding:

- categorical color embedding for the 16 board values;
- sparse grid/local-patch encoder plus object/component tokens;
- recent action and action-effect history tokens;
- candidate-action embeddings;
- a small multimodal projection or residual adapter where a pretrained encoder
  is used.

The original large input embedding and n-gram embedding tables should remain
frozen initially. ARC-AGI-3's main uncertainty is goal and causal-action
inference, not missing lexical vocabulary.

## Output heads

The useful output-head decomposition is:

- legal control/action-type classification with an action mask;
- candidate click/object scoring rather than an unrestricted 64x64 click map;
- board-change/no-op and object-motion prediction;
- expected level-completion value or progress value;
- uncertainty/abstention head used to decide whether the base agent should
  continue, probe, retry, or ask for a new hypothesis.

The output should retain a residual path to the fixed heuristic prior. A
standalone action classifier has not been sufficient: the simple pairwise
control ranker reached only `60.9%` validation pairwise accuracy versus `70.6%`
for repeat-last-control, and the earlier click ranker reached `15.4%` top-1
versus `32.0%` for the production fallback.

Do not initially fine-tune the 27B model's 248,320-token language output head.
At hidden size 2,560, that head alone is approximately `0.636B` parameters.
Tuning it has a large parameter cost, changes the language/tool-call interface,
and does not directly address the observed spatial goal-selection failure.

## Candidate local model shape

```text
color/sparse-grid representation + object tokens + action-effect history
                              |
                              v
candidate-action cross-attention
       (object-relative coordinates + optional axial 2D RoPE)
                              |
                              v
fixed heuristic/pretrained prior + residual operator/value logits
                              |
        +---------------------+----------------------+
        |                     |                      |
 control/action head   click/candidate head   effect/value/uncertainty
```

The model should be invoked primarily at bounded intervention checkpoints. It
is not intended to replace Qwen's long-form reasoning or to run a long online RL
update inside the scored notebook.

## Required experiment order

1. Extend the data from successful preference pairs to game-disjoint
   counterfactual state/action/effect and recovery examples.
2. Build a small candidate actor plus residual value/effect model.
3. Compare it against repeat-last, the production heuristic, and a simple BC
   baseline on complete held-out games.
4. Isolate the 2D RoPE ablation against the positional-encoding controls.
5. Isolate frozen and trainable input adapters.
6. Isolate single-head and multi-head output designs.
7. Only after those pass may an exact-checkpoint LoRA/QLoRA or head adaptation
   be considered.

Experiments must change one architectural variable at a time. The primary
metric is complete-game RHAE plus completed levels, not training loss, action
accuracy, or a canonical-next-state hit rate alone. Use four passes for
coarse screening and at least eight passes for a serious finalist. Reject any
gain that appears only on training games or fails the fixed hard-tail panel.

## Current blockers and decision

- The exact 27B serving target is not locally executable in the 32 GiB vGPU
  environment: the public serving-family configuration is roughly 176B total
  parameters with about 6B active parameters, before its large multimodal
  context and external embedding path.
- No training process has been started.
- Architecture changes cannot repair weak action labels or a game-leaky
  validation design, so data and evaluation gates come first.
- The selected first model direction is a lightweight spatial candidate encoder
  with axial/relative 2D positional attention, a residual operator/value output
  over the fixed heuristic prior, and task-specific heads.
- Direct fine-tuning of the 27B input embedding, n-gram embedding, or language
  output head remains deferred until there is an exact target checkpoint,
  demonstrated deployability, a bounded memory smoke test, and game-disjoint
  evidence that the local architecture teaches transferable causal behavior.

Evidence basis:

- `research/SERVING_MODEL_ARCHITECTURE_20261023.md`
- `research/ARC3_FINETUNE_PREFLIGHT_20261025.md`
- `research/ARC3_PREFERENCE_DATASET_AUDIT.md`
- `research/ARC3_CLICK_RANKER_AUDIT.md`
- `research/LOCAL_EVALUATION.md`
