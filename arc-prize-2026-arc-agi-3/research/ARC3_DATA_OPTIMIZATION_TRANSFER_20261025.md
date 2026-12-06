# ARC-AGI-3 Data Optimization and Transfer Plan

Recorded:

- UTC: `2026-10-25T03:20:32Z`
- UTC+8: `2026-10-25T11:20:32+08:00`

Scope: data construction, augmentation, filtering, labeling, source mixing,
active collection, and per-game adaptation for ARC-AGI-3. This document records
the conclusions from the local data discussion and two additional scans of the
Kaggle score-climb skill. It does not authorize model training, a remote dev
run, a kernel push, or a competition submission.

## Core decision

ARC-AGI-3's highest-value data work is not ordinary image augmentation. The
primary objective is to increase the density and causal quality of
`(observable state, action, effect, future outcome)` examples.

The preferred hierarchy is:

```text
data correctness and provenance
  > counterfactual action labels
  > unknown/hard-negative treatment
  > source-aware mixture and distribution balance
  > multi-view and multi-horizon examples
  > semantic-preserving transformations
  > synthetic data
```

More rows are useful only after their action semantics, labels, and source
distribution are trustworthy.

## Skill evidence reviewed

The following cases were inspected through the skill's case cards, deep case
books, boundary notes, technique map, and GM claim snapshots. Evidence grades
are relative and do not imply ARC-AGI-3 score transfer.

| Skill case | Transferable observation | Evidence |
|---|---|---|
| `google-research-identify-contrails-reduce-global-warming` | A `0.5`-pixel label/input misalignment blocked flip/rot90 augmentation and TTA; after diagnosis, 8-mode TTA added about `+0.006` | High for source case; medium cross-domain |
| `arc-prize-2024` | Color remapping added about `+2%` to a solver; per-task TTT raised solved tasks from `11` to `33` | Self-report + code/paper; high for static ARC, conditional here |
| `arc-prize-2025` | TTT + AIRV / multi-view inference was a major static-ARC lever; synthetic puzzles and multi-view reranking were prominent | Self-report + code/paper; high for static ARC |
| `um-game-playing-strength-of-mcts-variants` | Symmetry augmentation needs every coupled target inverted; balanced OOF gap required reversing Balance as well | High; multi-team evidence |
| `biohub-cell-tracking-during-development` | Sparse labels require masking unknown predictions from loss; local `2x4x4` masks avoid hallucinating a whole object | High/medium-high |
| `learning-equality-curriculum-recommendations` | Hard negatives and batch composition materially affect retrieval; over-difficult negatives can become false negatives | High |
| `fide-google-efficiency-chess-ai-challenge` | Data filtering and position-distribution flattening mattered more than another architecture tweak | High |
| `csiro-biomass` | Correct group split reduced CV-LB gap from `0.1189` to `0.0268`; multi-view inputs and auxiliary heads helped | High/medium-high |
| `feedback-prize-effectiveness` | Contiguous span masking at `40–50%` with span length `3–15` added around `+0.02–0.03` | Medium-high |
| `bengaliai-speech` | Noisy labels required MOS/WER filtering and relabeling; local/public divergence signalled learning the noise | Medium-high |
| `birdclef-2023` | A JSON-ingestion bug suppressed data; strict later filtering to `822` species with `>10` representatives added about `+1` public and `+2` private | Medium-high |
| `fathomnet-out-of-sample-detection` | Classes with fewer than 10 examples were merged into unknown; label smoothing helped noisy labels | Medium-high |
| `learning-agency-lab-automated-essay-scoring-2` | Train/test adversarial AUC was `0.65–0.675`; source-aware two-stage training added about `+0.015` public | High/medium-high |
| `jigsaw-agile-community-rules` | Removing source-specific `subreddit` added `+0.007`; low-fidelity synthetic data hurt | High |
| `playground-series-s3e11` | Deduplication compressed about 360k rows to about 3k groups and accelerated development | Medium-high |
| `pii-detection-removal-from-educational-data` | Targeted high-fidelity synthetic data (2,355 Mixtral documents) moved public score `0.854→0.888` | High |
| `benetech-making-graphs-accessible` | Type classifier plus type-specific branches outperformed one universal model; synthetic adaptation preceded real-data specialization | High |
| `birdclef-2025` | Temporal chunk size and multi-window views changed performance; multi-round self-training required careful confidence control | High for audio; medium cross-domain |
| `mitsui-commodity-prediction-challenge` | Online retraining helped one entrant but was confounded by small test windows and variance | Medium; conditional |
| `nbme-score-clinical-patient-notes` | Soft labels and unknown masking handled annotation noise better than forcing a hard single label | High |

Skill repository gate: `scripts/doctor.py` passed `16` checks with `1`
expected external-link warning and `0` failures.

## Data tiers

### Tier 1: one-step counterfactual transitions

At exact restorable public-engine states, execute all reasonable candidates:

```text
same observable state
  -> control candidates
  -> component/click candidates
  -> interaction candidates
  -> immediate observed effect
```

Required labels:

- `no_op`;
- `hud_only`;
- `local_change`;
- `global_change`;
- `shape_change`;
- `level_completed`;
- changed-cell bbox and area;
- matched object moves;
- new-state/novelty flag;
- unknown/ambiguous status.

Never infer a negative merely because an action did not occur in an optimal
route.

### Tier 2: candidate groups and short-horizon outcomes

For each state, retain the candidate set together so pairwise/listwise models
can compare actions under identical context:

- heuristic prior rank;
- each candidate's immediate effect;
- 2-5-step progress;
- contradiction/recovery indicator;
- time-to-level-completion hazard;
- whether the level remains unfinished at the observation boundary.

Censored unfinished episodes remain censored, not hard negatives.

### Tier 3: episode and intervention outcomes

Maintain full-level and full-game outcomes:

- completed levels;
- RHAE components;
- actual actions/tokens/wall time;
- treatment flags for fork/retry/probe;
- factorial arm (`base`, `fork`, `retry`, `stack`);
- whether the branch recovered or locked in a wrong goal.

This tier is required for outcome-aware ranking and causal intervention models.

## Data provenance and parsing audit

Inspired by the `birdclef-2023` ingestion bug and PII token-alignment failures.

For every replay or event stream, record:

- source family, model revision, harness version, scheduler, prompt schema;
- event file version and parser version;
- number of events read, parsed, linked to actions, and linked to boards;
- dropped-record reasons;
- action row/column mapping and `ACTION6` coordinate convention;
- frame/animation handling;
- exact source and derived-file hashes.

Create per-game reconciliation counters:

```text
events_seen
actions_seen
actions_parsed
transitions_verified
boards_hashable
level_transitions
prompt_checkpoints
level_start_frames
```

Any systematic mismatch blocks model training until repaired.

## Label-noise and contradiction filtering

Inspired by `bengaliai-speech`.

Flag transitions with:

- identical state/action but different observed effects across executions;
- action without the environment action counter advancing;
- frame changing without an action, except known animation/level transitions;
- action pointing to a non-existent/illegal coordinate or component;
- source/frame hash mismatch;
- impossible level/object motion;
- local model improving while held-out complete-game performance degrades.

Recommended workflow:

1. train/use a baseline model;
2. inspect errors and contradictions;
3. remove or relabel only the top-noise stratum;
4. retrain and check whether local and held-out signals become more consistent;
5. never clean solely because a state looks unusual.

`playground-series-s3e21` warns that aggressive cleaning can hurt: the untouched
competition data was second-best for one participant. Rare-looking ARC states
may be valid mechanics.

## Unknown and rare-class handling

Inspired by `fathomnet` and `biohub`.

Rules:

- an untested action is `unknown`, not a negative;
- an unverified alternative in a successful route remains unlabeled;
- an effect class represented in fewer than a pre-registered number of games is
  merged into `rare_change`/`unknown_event`;
- ambiguous HUD vs gameplay changes may use soft labels;
- rare actions seen in only one game cannot define a global action class.

Keep masked/unknown samples because they can train representation features,
but exclude them from direct negative-loss terms.

## Multi-source data governance

Inspired by `learning-agency`, `jigsaw`, `birdclef`, and `deep-past`.

Potential sources:

- current D-prime/memory agent traces;
- Tufa public example traces;
- earlier candidate versions;
- official human replays;
- public benchmark trajectories;
- exact-engine counterfactual rollouts;
- targeted synthetic states;
- generated OOD games used for evaluation only.

### Source-aware mixture

1. Label each record by source family and runtime configuration.
2. Train a source classifier from observable features.
3. High source-classification AUC means a strong shortcut exists.
4. Compare:
   - source-balanced sampling;
   - source weighting;
   - broad-source pretraining then target-family fine-tuning;
   - target-only training.
5. Use the source labels for stratification and weighting, but do not expose
   source ID as a prediction feature.

### Source-dropout and shortcut removal

Randomly mask or remove:

- policy/source name;
- run identifier;
- game ID;
- absolute action index;
- public-coordinate patterns;
- source-specific prompt formatting;
- static HUD/rendering artifacts where they are not gameplay-relevant.

This follows the `jigsaw` result where removing `subreddit` added `+0.007`
because it encoded an artificial repeat/source shortcut.

## Near-duplicate compression

Inspired by `playground-series-s3e11` and overlapping-tile removal in medical
CV.

Define three hashes:

- full-frame hash;
- gameplay/frame hash excluding known HUD/animation;
- object-graph approximate hash.

Group exact and near duplicates, then:

- retain one representative for representation training;
- retain group frequency as a sample weight;
- preserve every distinct counterfactual action for the same state;
- never split the same state group across training and validation;
- sample at most a pre-registered number of near-identical frames per level.

This prevents long repeated-action segments from dominating the model.

## Action-consistent transformation augmentation

Inspired by `um-game-playing-strength` and the contrails alignment audit.

Only apply a geometry/colour transform when all of the following are transformed
consistently:

- board;
- action direction;
- click coordinates;
- candidate-object identifiers;
- effect/delta labels;
- object-motion labels.

Suggested sequence:

1. inventory candidate transforms;
2. execute original and transformed actions in the exact engine;
3. verify equivalent normalized effects;
4. accept the transform only if parity passes;
5. check original versus inverse-transformed OOF predictions;
6. keep the transform only if the consistency gap is small.

Do not assume rotational, mirror, translation, or palette invariance. ARC games
may use direction, colour, or absolute position semantically.

## Decision-level test-time augmentation

Inspired by static-ARC AIRV and contrails TTA, adapted to interactive scoring.

Compute multiple views of the same observation:

- original;
- verified mirror/rotation;
- palette-normalized view;
- object graph;
- before/after delta;
- local crop around the active object.

Score the same candidate action under each view, invert transforms, and fuse
scores. Execute only one environment action. Do not execute multiple TTA
actions in the live game.

## Multi-view and multi-horizon examples

Inspired by `csiro-biomass` multi-view input and `birdclef-2025` multi-window
inference.

Views of the same checkpoint:

- raw grid;
- object/component graph;
- change/delta map;
- HUD/gameplay split;
- local crop;
- recent 4-step history;
- recent 16-step history;
- recent 32-step history;
- full-level prefix summary.

All views share the same target. Use grouped weighting so one checkpoint with
eight views is not counted as eight independent games.

## Small contiguous masked pretraining

Inspired by `biohub` local `2x4x4` masks and `feedback-prize` contiguous span
masking.

Use auxiliary self-supervised tasks:

- mask one object or compact bbox;
- mask a short row/column segment;
- mask a local action-effect transition;
- predict colour, shape, position, motion, or changed object.

Avoid masking large portions of the whole board, which can reward hallucinating
a plausible scene rather than learning local causal structure. Masked pretraining
is auxiliary; exact engine labels remain the primary supervision.

## Targeted synthetic data

Inspired by `pii-detection` targeted synthesis and `benetech` synthetic
adaptation followed by real-data specialization.

Generate only where the target state or mechanism can be verified:

- rare no-op/HUD examples;
- ambiguous same-colour/same-shape click candidates;
- object configurations at different relative positions;
- control/effect combinations rare in real logs;
- transition-balanced click candidates;
- verified symmetry variants.

Do not generate arbitrary static ARC puzzles and treat them as ARC3 dynamics.
Do not assume a large synthetic corpus is beneficial: `jigsaw` observed that
synthetic data whose distribution did not resemble the target hurt, while
`pii-detection` gained strongly because its synthetic data covered the label
space and obeyed the format.

Recommended training order where synthetic data is used:

```text
broad synthetic/auxiliary representation adaptation
  -> exact-engine counterfactual specialization
  -> high-quality target-policy fine-tuning/evaluation
```

## Type-aware data buckets

Inspired by `benetech`'s classifier plus type-specific branches.

Maintain observable scene buckets:

- control-dominant;
- click-dominant;
- control/click mixed;
- interaction-oriented;
- global transformation;
- HUD/animation-heavy;
- cycle/stagnation.

Balance and report by bucket. A bucket supported by only one game is not a
global pattern. Scene bucketing may use observable action effects and must not
use game ID.

## Active counterfactual labeling

Inspired by cascade/selective inference examples such as Jigsaw's uncertain
sample reranking.

Use a cheap model on all available states, then spend exact-engine rollout
compute on states with:

- high effect-class entropy;
- disagreement between simple models;
- high predicted loss;
- rare effect/action class;
- observed-versus-predicted effect mismatch;
- large candidate utility margin uncertainty.

Mix targeted and random/game-balanced samples. Pure uncertainty sampling would
over-represent confusing tails and distort the training distribution.

## Per-game adaptation prefix

Inspired cautiously by `jigsaw` online adaptation and `mitsui` periodic
retraining; the latter has confounding and only medium evidence.

At the beginning of a hidden game:

- collect the first 8-32 observed transitions;
- update only a small Bayesian/logistic/effect-count model;
- keep the global model frozen;
- reset or shrink the adaptation at a level change/reset;
- compare adapted and unadapted policies on game-held-out public experiments.

Do not update the 27B model online. Do not treat a few transitions as sufficient
to relearn a game's mechanics.

## Multi-positive and soft targets

Inspired by `nbme` soft labels and unknown masking.

When multiple actions are valid:

- mark all verified advancing actions as positive;
- use support counts or soft preference weights rather than one forced label;
- keep unknown alternatives masked;
- use hard negatives only after counterfactual execution confirms no progress.

Outcome labels across repeated passes should be stored as probabilities/frequencies
before any hard thresholding.

## Temporal and outcome sampling

Sample checkpoints across:

- first 1-8 actions for early-goal lock-in;
- middle of a level;
- late stagnation/cycle;
- immediately before level completion;
- recovery after contradiction;
- deeper levels and repeats;
- rare effect transitions.

Flatten the raw distribution so a few long action-heavy games do not dominate.
This follows the spirit of FIDE piece-count flattening and Deep Past hard
sample resampling.

## Data versioning and leakage controls

Every record should include:

```text
record_id
source_id
source_family
model_revision
harness_version
parser_version
game_group
level
checkpoint_index
state_hash_full
state_hash_gameplay
object_graph_hash
candidate_set_id
action
action_valid
effect_class
effect_confidence
changed_bbox
object_moves
completion_horizon
censored
sample_weight
training_allowed
split
```

Split rules:

- split by game group;
- keep all checkpoints from one game in one split;
- keep all actions of one state group in one split;
- select hyperparameters only within training folds;
- keep the fixed eight-game holdout untouched until final comparison;
- use `training_allowed=false` panels for evaluation only.

## Priority order

### P0

1. Provenance/parser reconciliation and action-coordinate parity.
2. Exact one-step counterfactual transitions.
3. Unknown masking for untested alternatives.
4. Near-duplicate grouping with sample weights.
5. Source-family audit and balanced sampling.
6. Gamegroup CV and data-quality manifests.

### P1

7. Noise/contradiction filtering with held-out consistency checks.
8. Hard-negative mining among confusable candidates.
9. Type-aware scene buckets and distribution flattening.
10. Targeted synthetic states from the exact engine.
11. Multi-view and multi-horizon examples.

### P2

12. Verified action-consistent symmetry/palette transforms.
13. Decision-level TTA over scoring views.
14. Small contiguous masked pretraining.
15. Active counterfactual labeling.
16. Bounded per-game adaptation prefix.

### P3

17. Strong-teacher soft labels/pseudo-labels only when exact labels are absent.
18. Full factorial intervention data and uplift labels after remote A/B.

## Early kill rules

- Any action/coordinate/parsing parity violation blocks training.
- A transform that is not semantically verified is discarded.
- A data source that improves only training/in-distribution metrics is removed
  or downweighted.
- Cleaning that reduces held-out completion is reversed.
- A rare class with no cross-game support is collapsed to unknown.
- Duplicate/near-duplicate weighting that changes ranking without complete-game
  gain is rejected.
- More data is rejected if it increases variance or hurts hard-tail coverage.
- Per-game adaptation is rejected if it requires large updates, oscillates, or
  fails to beat the frozen global model on held-out games.

## Explicit non-goals

- Do not apply mixup/cutmix to different game mechanics while keeping the
  original action label.
- Do not rotate/reflect boards without transforming action directions and click
  coordinates.
- Do not perform TTA by consuming multiple actual environment actions.
- Do not treat unselected actions as negatives.
- Do not train on game ID, source ID, or absolute public coordinates.
- Do not train on `parametric_25` or Skyfall generated data.
- Do not massively expand synthetic data before a targeted quality check.
- Do not run hyperparameter search against the fixed holdout.
- Do not use remote compute for data development or training.

## Current state

No new training, remote dev, or submission has been started from this plan. The
first implementation gate is a reproducible data manifest with provenance,
action-coordinate parity, and exact counterfactual labels.

Reference plan:

- `research/ARC3_MACHINE_LEARNING_DISCUSSION_20261025.md`
- `research/ARC3_ATTENTION_IMPROVEMENT_PLAN_20261025.md`
- `research/ARC3_PREFERENCE_DATASET_AUDIT.md`
- `research/LOCAL_EVALUATION.md`
