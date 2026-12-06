# ARC-AGI-3 Machine-Learning Discussion

Recorded:

- UTC: `2026-10-25T02:55:24Z`
- UTC+8: `2026-10-25T10:55:24+08:00`

Scope: traditional machine learning and auxiliary model directions for the
local ARC-AGI-3 candidate. This document records strategy and proposed
experiments. It does not authorize model training, a remote dev run, a kernel
push, or a competition submission.

## Core decision

Machine learning should not initially try to predict the complete next action
from the full board. Its highest-value role is a bounded checkpoint controller:

```text
Qwen: interpret goals and propose candidate operators
  -> deterministic operator layer: generate 2-3 plausible candidates
  -> traditional ML: predict action effects, utility, risk, and intervention value
  -> safety layer: fall back to the existing heuristic when confidence is low
```

The model should answer questions such as:

- Will this candidate be a no-op or HUD-only change?
- Which candidate is most likely to cause gameplay progress?
- Is a probe, early fork, or retry worth spending actions on now?
- Does the latest transition contradict the current goal/action-effect model?

The objective remains complete-game RHAE and completed levels. Action ranking,
effect classification, probability calibration, and canonical-state hits are
intermediate diagnostics, not standalone promotion evidence.

## Existing evidence and failed attempts

Two earlier traditional-ML attempts were tested and rejected:

- a pairwise control ranker reached `60.9%` game-disjoint validation accuracy,
  below the `70.6%` repeat-last-control heuristic;
- a 19-feature listwise click ranker reached `15.4%` leave-one-game-out top-1,
  below the `32.0%` production click fallback.

The click ranker's feature set included strong absolute or layout-specific
signals such as center row/column, component distance to the layout edge, and
touches-border. Such features can memorize public-game layouts and do not
establish cross-game rule transfer.

The current preference dataset is also insufficient as-is:

- positive actions come from successful routes;
- the rejected action in a preference pair is plausible but not always
  counterfactually proven harmful;
- there are only `519` real Tufa no-op hard negatives;
- successful-only data contains little recovery, contradiction, or repeated
  failure behavior.

Architecture or model-capacity changes cannot repair those label problems.

## Preferred ML architecture

The intended hierarchy is:

1. deterministic perception and candidate generation;
2. shared action-effect and value heads;
3. optional per-game adaptation;
4. calibrated uncertainty and abstention;
5. existing heuristic fallback.

This is a residual/meta-controller design, not a replacement model for the
large agent.

## Traditional-ML method assessment

| Method | Appropriate task | Decision |
|---|---|---|
| L2 Logistic / linear pairwise ranker | Interpretable candidate ranking and baseline | Required first baseline |
| LightGBM / XGBoost | Action-effect classification, trigger prediction, candidate reranking | Highest-priority nonlinear tabular model |
| Random Forest / ExtraTrees | Noisy small-data comparison and ensemble member | Secondary; keep only with out-of-fold gain |
| kNN / cosine retrieval | Similar local state or action-effect retrieval | Auxiliary; high coordinate-memorization risk |
| KMeans / PCA / spectral clustering | State/effect prototypes and diagnostics | Useful for representation analysis, not a final policy |
| Bayesian Logistic / Beta-Dirichlet counts | Per-game adaptation and uncertainty | Promising low-risk local adaptation |
| Conformal prediction | Abstention and trigger calibration | Promising safety layer |
| Discrete-time hazard/survival model | Time-to-level-completion and retry timing | Promising score-oriented decision model |
| Uplift / treatment-effect model | Which states benefit from fork or retry | Later, after real factorial data |

If LightGBM does not materially beat Logistic on game-disjoint validation, the
simpler Logistic model should be retained.

## Improvement directions

### P0. Counterfactual action-effect model

Replace imitation over successful-route preferences with labels obtained by
executing candidate actions from restored exact public-engine states.

Primary effect classes:

```text
no-op
HUD-only
local gameplay change
global/shape change
level completed
```

Useful auxiliary targets:

- changed-region bounding box;
- object translation;
- appearance/disappearance of an object;
- interaction availability;
- whether the transition creates a previously unseen state;
- short-horizon completion probability.

Start with multinomial Logistic, then compare LightGBM using the identical
label set and game-disjoint folds.

Features should be object- and relation-centric:

- candidate action type and direction;
- whether that action was recently tried;
- recent action-effect state for the candidate;
- candidate object color, shape, area, height, and width;
- position relative to the active object, player, or last click;
- object graph degree, adjacency, overlap, and containment;
- change region, border ratio, and HUD likelihood;
- no-op streak, cycle period, and stable-effect run length;
- candidate-set size and agreement between candidates;
- level action count, token budget, and remaining episode budget.

Do not use game ID, source filename, hidden state, baseline action count, or
absolute public-route coordinates.

### P0. Meta-label residual ranker

Treat the existing heuristic as the primary policy and train a secondary model
to decide whether its first choice should be overridden:

```text
final_score(candidate)
  = heuristic_score(candidate)
  + margin * learned_residual(candidate)
```

Only override the heuristic when the learned residual exceeds a pre-registered
margin. Otherwise, use the original fallback. This bounds the damage from a bad
model and makes the learned model a true residual controller.

Compare:

1. fixed heuristic;
2. Logistic override classifier;
3. LightGBM LambdaRank over the same candidate sets;
4. ExtraTrees as a robustness member.

The key metric is not overall top-1 accuracy. It is the win/loss/tie outcome of
states where the ML model actually overrides the heuristic.

### P1. Uncertainty-aware intervention model

Replace purely fixed intervention thresholds with an ML signal that estimates
whether another probe or a changed goal is now useful.

Candidate signals:

- entropy of the action-effect distribution;
- disagreement between Logistic and LightGBM;
- conformal prediction-set size;
- mismatch between predicted and observed action effects;
- utility margin between the top two operators;
- inability of recent transitions to explain the current observation.

Possible intervention actions:

- continue the current operator;
- execute one distinguishing probe;
- switch goal hypothesis;
- early fork;
- one-shot retry;
- abstain and retain the deterministic heuristic.

This model should be evaluated against the fixed 50-action/180-repeat,
early-fork, and retry policies. A learned trigger is useful only if it reduces
unnecessary probes while preserving or increasing completed levels.

### P1. Hierarchical per-game adaptation

Hidden games have distinct mechanics, so a single global model may learn
public-game idiosyncrasies. Use a shared prior with a bounded per-game residual:

```text
prediction = shared_global_prior + shrunken_current_game_residual
```

Low-risk implementations:

- global Logistic plus current-game L2-shrunk linear correction;
- Beta/Dirichlet posterior counts for control and click effects;
- per-game calibration of the shared model's probabilities;
- last-16-to-32-transition update with a hard trust-region limit.

Reset or substantially shrink the local residual when:

- the level changes;
- the background or board layout changes discontinuously;
- recent action-effect relationships stop predicting outcomes;
- an explicit RESET occurs.

No gradient updates to the large model are involved.

### P2. Discrete-time hazard / survival model

The current retry threshold asks whether enough actions have elapsed, but the
better question is:

> What is the probability of completing the current level within the next
> 60-120 actions if the current policy continues?

Use right-censored trajectories. A level that remains incomplete at the end of
the observation window is censored, not an ordinary negative label.

Possible features:

- level action count and elapsed wall-clock/token budget;
- recent productive-change rate;
- no-op/HUD-only rate;
- cycle persistence;
- remaining candidate diversity;
- prior level completion pace;
- hard-tail indicators available to the agent.

Start with a small Logistic hazard model before considering a tree ensemble.
Use it to choose one-shot retry timing or budget handoff, not to abandon a
level solely because a hazard model is pessimistic.

### P2. Uplift / causal intervention model

After running the real four-arm `base / fork-only / retry-only / stack`
factorial experiment, model which states benefit from each intervention:

```text
tau(state) = E[outcome | treatment=1, state]
           - E[outcome | treatment=0, state]
```

This is more useful than estimating a single average fork or retry gain. A
first implementation can use treatment-interaction Logistic/GBDT models. A
causal forest is only justified after the factorial sample is large enough and
game-held-out validation is stable.

The response variable must be outcome-oriented, such as completed levels,
RHAE, or a censored completion indicator, not merely canonical action match.

### Optional support-retrieval model

kNN, PCA, or clustering may be useful as diagnostics or support models, not as
the primary policy:

- canonicalize animation and HUD-only changes;
- retrieve similar local object configurations;
- cluster action-effect signatures;
- identify rare states where model predictions disagree.

Cross-game nearest-neighbor matching must exclude game identity and raw absolute
coordinates. Any ensemble contribution requires an independent out-of-fold gain.

## Multi-fidelity data plan

Use three label tiers instead of treating every successful-route step as a
fully labeled preference:

1. Cheap one-step counterfactual labels:
   - no-op/change class;
   - changed bbox and objects;
   - object translation;
   - immediate level completion.
2. Medium-cost 2-5-step short-horizon outcomes:
   - short-term progress;
   - contradiction and recovery;
   - completion hazard.
3. Expensive episode labels:
   - full-level completion;
   - final RHAE;
   - intervention outcome from factorial A/B.

For successful-only data, use positive-unlabeled or censoring-aware treatment
where appropriate. Do not automatically label every unobserved alternative
action as a hard negative.

Training data must come from resources whose license and competition rules
permit training. `parametric_25` and the Skyfall generated panel remain
evaluation-only unless separate training permission is established.

## Validation contract

- Use game-level GroupKFold or leave-one-game-out for model selection.
- Keep the fixed 17-game train / 8-game validation split as an outer holdout.
- Put all hyperparameter selection inside training folds.
- Report per-game win/loss/tie and game-cluster bootstrap intervals.
- Evaluate on both state-level labels and complete-game proxy outcomes.
- Use four paired passes for coarse screening and at least eight for a serious
  finalist.
- Require paired mean RHAE improvement of at least `+1.0` and net completion
  improvement of at least `+2` under the existing local promotion contract.
- Reject gains concentrated in one game, one pass, or training-only games.

## Execution order

1. Build and audit game-disjoint counterfactual effect labels.
2. Compare L2 Logistic and LightGBM on the same effect target.
3. Train a meta-label residual ranker over the fixed heuristic.
4. Add conformal-style abstention and model-disagreement thresholds.
5. Test hierarchical per-game adaptation with strict shrinkage.
6. Build a small Logistic hazard model for retry/stopping timing.
7. Evaluate uplift only after real factorial data exists.
8. Consider richer neural or RL models only if these simpler models expose a
   real learnable signal.

## Explicit non-goals

- Do not train a full-board action classifier from the current 5,996
  preference records.
- Do not include game ID or absolute layout coordinates as scoring features.
- Do not optimize only top-1 action accuracy or canonical-state hit rate.
- Do not promote an ensemble without a game-held-out incremental gain.
- Do not use ML to reset a game without evidence that resetting improves the
  score outcome.
- Do not train in parallel with another job.
- Do not use online compute for training or repeated hyperparameter search.

## Current state

No model training has started. The next gate is counterfactual data
construction and a Logistic/LightGBM preflight, not a large-model fine-tune.

Evidence basis:

- `research/ARC3_PREFERENCE_DATASET_AUDIT.md`
- `research/ARC3_CLICK_RANKER_AUDIT.md`
- `research/ARC3_OPTIMAL_ROUTE_RANKING_AUDIT.md`
- `research/ARC3_MODEL_ARCHITECTURE_DISCUSSION_20261025.md`
- `research/LOCAL_EVALUATION.md`
- `research/ARC3_FINETUNE_PREFLIGHT_20261025.md`
