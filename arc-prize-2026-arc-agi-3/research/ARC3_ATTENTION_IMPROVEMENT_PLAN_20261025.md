# ARC-AGI-3 Attention Improvement Plan

Recorded:

- UTC: `2026-10-25T03:01:40Z`
- UTC+8: `2026-10-25T11:01:40+08:00`

Scope: attention-based improvements for the local ARC-AGI-3 candidate. This is
a design plan, not authorization for model training, a remote dev run, a kernel
push, or a competition submission.

## User decision

The user's current guidance on attention ends with this document. The plan
below should be retained as the working attention direction and developed
independently under the existing project constraints.

## Core decision

Do not begin by modifying the attention stack inside the scored 27B model.
Instead, add a small, deployable auxiliary attention model that operates on
structured observable state and produces bounded candidate scores, action
effect predictions, uncertainty, and intervention signals.

The target architecture is:

```text
Qwen: interpret goals and propose candidate operators
  -> deterministic operator layer: generate 2-3 plausible candidates
  -> small hierarchical attention model: relation, effect, history, uncertainty
  -> residual score over the fixed heuristic
  -> safe fallback when confidence is low
```

The primary objective remains complete-game RHAE and completed levels. Attention
accuracy, top-1 action accuracy, canonical-state hits, and attention maps are
diagnostics, not standalone promotion evidence.

## Why not modify Qwen attention first

- The scoring family is a large MoE model with a heterogenous attention stack:
  the public serving-family configuration has 12 full-attention layers and 36
  linear-attention/Mamba-family layers.
- Positional/RoPE behavior is already integrated into the serving kernels. A
  structural attention change requires matching retraining and serving support.
- The exact scored checkpoint is not executable in the 32 GiB local vGPU
  environment, and no exact deployable adapter path has been established.
- Current data is not yet strong enough to attribute a gain from a Qwen
  attention change rather than run variance or prompt behavior.

A later exact-checkpoint LoRA on attention projections is possible, but only
after the data, deployability, and game-disjoint evaluation gates are met.

## Preferred auxiliary attention architecture

```text
current board
  ├─ local cell/patch tokens
  ├─ component/object tokens
  ├─ delta/change tokens
  └─ HUD/telemetry tokens (separate stream)

recent transitions
  └─ action + observed effect + changed-object tokens

candidate operators
  └─ continue / probe / control / click-candidate queries

object tokens ──────┐
effect history ─────┼─ candidate cross-attention
HUD tokens ─────────┘
                       ↓
          residual candidate scores
          effect/no-op prediction
          level-completion value
          uncertainty / abstention
```

The model should be small, preferably a few million parameters, and invoked only
at bounded decision checkpoints or candidate-ranking events.

## Attention modules

### 1. Candidate-action cross-attention

Each legal or plausible candidate action is represented as a query token.
Object, scene, and recent-effect tokens form the keys/values:

```text
action type query
  x component/player/target tokens
  x recent action-effect tokens
  -> candidate-specific context
```

This is preferred over a single global policy pass because:

- it conditions each candidate on the objects that candidate can affect;
- it supports a variable number of candidates;
- it naturally handles control and click modalities;
- it avoids producing a dense 64x64 action map over mostly empty cells.

### 2. Object and relational attention

Use deterministic component extraction to create object tokens:

- color;
- shape/signature;
- area and bbox;
- height/width;
- position relative to the active object or player;
- movement vector from recent frames;
- frequency and rank within the scene;
- adjacency, overlap, containment, and alignment relations;
- whether the object was recently clicked or interacted with.

Attention logits should include relational bias features in addition to learned
Q/K interactions:

- `dx/dy`, Manhattan distance, and normalized distance;
- same color/shape/area;
- contacts or overlaps;
- contained in the same region;
- aligned rows/columns;
- candidate action direction relative to the object;
- proximity to the last changed region.

This makes the model learn higher-level interactions rather than rediscovering
basic geometry from a very small number of public games.

### 3. Temporal action-effect attention

Represent each of the last 16-32 transitions as a token:

- action identity;
- coordinate or direction;
- effect class: no-op, HUD-only, local, global/shape change, level-up;
- changed-region bbox;
- matched object motions;
- cycle/no-op flags;
- whether the state was novel in the current episode.

Candidate queries cross-attend to this history. This lets the model ask
questions such as:

- Has this operator already failed in a similar state?
- Did the same operator produce a stable effect recently?
- Is the current board part of a recurring cycle?
- Did the observed effect contradict the expected effect?

Use two temporal scales:

- short window, approximately 4-8 transitions, for immediate action effects;
- long window, approximately 16-32 transitions, for cycles, contradictions,
  and goal lock-in.

### 4. HUD/gameplay dual-stream attention

Separate HUD-like and gameplay-like tokens:

- border-only and timer-like changes go to the HUD/telemetry stream;
- gameplay objects, player, goals, and interaction regions go to the gameplay
  stream;
- gameplay action queries can ignore HUD tokens through gating;
- value/telemetry queries may read both streams.

This prevents animations or counters from dominating candidate selection while
retaining them as evidence for stopping and value estimation.

### 5. Candidate-set self-attention

Before scoring, let candidate action tokens attend to each other:

- compare candidate directions;
- compare candidate object targets;
- include explicit `continue`, `probe`, `retry`, and `abstain` tokens;
- apply hard masks for currently illegal actions;
- preserve permutation invariance with a set-style layer.

This supports relative ranking without assuming an arbitrary candidate order.

### 6. Global scratch token

Maintain one or a few global summary tokens for:

- level-wide structure;
- current goal hypothesis;
- progress and budget;
- interaction availability;
- board-wide symmetry or transformation mode.

Global tokens provide context but should not replace object-level tokens; they
are an additional route for whole-board operations.

### 7. Two-dimensional position encoding

Use axial 2D RoPE or a relative positional bias for spatial attention:

- preserve `x/y` geometry rather than flattening the board into a one-dimensional
  sequence;
- retain absolute coordinates where clicks require exact location;
- also encode object-relative coordinates for translation and interaction
  reasoning;
- do not use absolute center row/column as the dominant feature for cross-game
  action ranking.

A pure convolutional encoder already has local translation equivariance, so 2D
RoPE is only relevant when the selected route uses spatial attention.

## Scene-conditioned multi-attention

A single attention pattern is insufficient for heterogeneous ARC games. Use
multiple attention paths selected or mixed from observable scene evidence.

### Scene-to-attention mapping

| Observable scene | Primary attention | Secondary attention |
|---|---|---|
| Keyboard/control-active | Player/target relational attention | Short action-effect history |
| Click-dominant | Pointer attention over component tokens | Click history and shape matching |
| Control/click mixed | Dual-stream candidate attention with INTERACT gate | Control/click effect cross-attention |
| Global board transformation | Low-resolution global tokens or row/column attention | Changed-region and symmetry features |
| Heavy animation/HUD | HUD/gameplay dual-stream attention | Short temporal difference, long cycle |
| Many small objects | Local-window attention plus object-set attention | Global scratch token |
| Long stagnation/cycle | 16-32 transition effect attention | Recent 4-step immediate effects |

Scene evidence should include only observable, hidden-parity-safe signals:

- effective control versus click ratio;
- current availability of `INTERACT`;
- HUD-only/local/global change ratios;
- number and density of components;
- active object/player bbox;
- recent no-op/state-cycle persistence;
- changed-region size and location;
- whether action effects have recently changed.

### First implementation: deterministic scene routing

Use explicit rules and masks to select attention biases before introducing a
learned router:

- high effective-control rate -> control/object-relative route;
- high effective-click rate -> component pointer route;
- border-only changes -> HUD suppression;
- near-full-board changes -> global patch or row/column route;
- many objects -> local-window plus object-set route;
- persistent cycle -> long temporal route;
- recent rule contradiction -> short temporal plus candidate probing.

This is auditable and acts as a strong baseline. It also avoids catastrophic
behavior when the router is uncertain.

### Later implementation: learned soft routing

After deterministic routing shows a signal, use a small router:

```text
weights = softmax(router_mlp(scene_summary))
attention_output =
    weight_uniform * uniform_attention
  + sum(weight_top2 * specialized_attention)
```

Recommendations:

- top-2 rather than top-1 in mixed games;
- one unconditional uniform/fallback route;
- no game ID, source filename, hidden source state, or absolute game-specific
  coordinates as router inputs;
- route at level or bounded window granularity, not permanently for the whole
  run;
- apply hysteresis so one HUD animation or one noisy transition cannot switch
  the route;
- fall back to uniform attention when router entropy is high or the top routes
  are nearly tied;
- monitor expert load to detect collapse;
- share most Q/K/V and encoder parameters across routes to reduce overfitting
  and model size.

A practical first parameterization is to share a common encoder and specialize
only the relation bias, token mask, temporal window, and a small route-specific
projection. This is less expensive and more stable than training several
independent full attention networks.

## Residual use of attention

The attention model should be a residual controller over the fixed heuristic:

```text
final_score(candidate)
  = heuristic_score(candidate)
  + margin * attention_residual(candidate)
```

If the residual is small, the route is uncertain, or model disagreement is
high, use the deterministic operator. This bounds the damage from attention
model errors and allows gradual promotion.

## Uncertainty and intervention signals

Attention maps alone are not reliable confidence or attribution. Use them only
as auxiliary features.

Better intervention signals include:

- action-effect class entropy;
- disagreement between attention and Logistic/LightGBM baselines;
- disagreement across route choices;
- conformal prediction-set size;
- predicted-versus-observed effect mismatch;
- small utility margin between top candidates;
- repeated failure of current predictions on the latest transition window.

Use these signals to decide whether to continue, probe, change a hypothesis,
early fork, or retry. A learned intervention model is useful only if it reduces
unnecessary probes while preserving or increasing completed levels.

## Training objectives

Use multi-task training with a primary decision objective and auxiliary
self-supervised objectives:

- action-effect classification;
- no-op/HUD-only prediction;
- changed-region and object-motion prediction;
- candidate pairwise/listwise ranking;
- level-completion value or hazard;
- uncertainty/abstention calibration.

Counterfactual next-state labels should be generated from the exact public
engine. Successful-only route imitation is insufficient and previously caused
game-specific ranking failures.

## Validation protocol

- Use game-level GroupKFold or leave-one-game-out.
- Preserve the fixed 17-game train / 8-game validation split as an outer
  holdout.
- Keep all hyperparameter selection inside training folds.
- Compare attention against Logistic, LightGBM, ExtraTrees, and fixed heuristic
  baselines on the same labels.
- Report per-game win/loss/tie and game-cluster bootstrap intervals.
- Use four paired passes for coarse screening and at least eight for a serious
  finalist.
- Require at least `+1.0` mean paired RHAE, at least `+2` net completed levels,
  and a game-cluster bootstrap lower bound above zero before promotion.
- Reject gains concentrated in one public game, one pass, or one route/expert.

## Experiment sequence

1. Build object/action-history token data and game-disjoint labels.
2. Establish Logistic and LightGBM baselines.
3. Train a uniform object/candidate attention model.
4. Add candidate-action cross-attention and pointer scoring.
5. Add temporal action-effect attention.
6. Add relational bias and 2D RoPE.
7. Add HUD/gameplay dual-stream attention.
8. Add deterministic scene routing.
9. Add learned top-1/top-2 routing.
10. Add uncertainty-based intervention on top of the best ranker.

Each step changes one variable. A more complex model is kept only if it beats
the simpler baseline on held-out games and complete-game outcomes.

## Early kill rules

- no held-out-game gain over Logistic/LightGBM;
- top-1 or effect accuracy improves but complete-game completion does not;
- gain is generated only by one game, one pass, or one attention route;
- route usage is highly correlated with game ID;
- one expert dominates almost all decisions;
- scene routing switches repeatedly on animation/HUD noise;
- hidden-parity evaluation uses game source, privileged actions, or absolute
  public coordinates;
- model exceeds the deployment artifact or latency budget without a clear
  completion gain;
- attention model cannot be run serially with the existing evaluation flow.

## Explicit non-goals

- Do not flatten all 4,096 cells into an unrestricted global attention stack as
  the first design.
- Do not use attention weights directly as explanations.
- Do not add many independent experts before a shared-object attention baseline
  works.
- Do not route by game ID.
- Do not let the attention model reset games without outcome evidence.
- Do not train in parallel with another job.
- Do not use remote compute for training or repeated hyperparameter search.
- Do not use `parametric_25` or Skyfall generated data for training unless
  separate permission is established.

## Current state

No attention model has been trained. The next gate is structured counterfactual
data plus a uniform object/candidate-attention baseline against traditional ML.

Evidence basis:

- `research/SERVING_MODEL_ARCHITECTURE_20261023.md`
- `research/ARC3_MACHINE_LEARNING_DISCUSSION_20261025.md`
- `research/ARC3_MODEL_ARCHITECTURE_DISCUSSION_20261025.md`
- `research/ARC3_PREFERENCE_DATASET_AUDIT.md`
- `research/ARC3_CLICK_RANKER_AUDIT.md`
- `research/LOCAL_EVALUATION.md`
- Kaggle score-climb `references/sim-engineering.md`: multi-entity attention,
  relational encoding, global scratch tokens, spatial 2D RoPE, and compact
  models are useful candidates, but the source numbers are historical analogies
  rather than ARC-AGI-3 score evidence.
