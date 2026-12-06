# ARC-AGI-3 Local Evaluation Contract

Date: 2026-10-23 UTC

## Purpose

The local evaluator is a decision instrument, not a second leaderboard. Its job
is to reject weak or unstable changes before they consume Kaggle compute and to
keep a local improvement directionally aligned with the final score.

The target is a stable silver-medal contender. A public notebook with a strong
headline score is only a baseline; a private delta must remain useful under
repeated sampling, game-level holdout, and hard-game tails.

## Experiment platform

The local platform is now implemented under `src/arc3_lab/`. Full usage and
artifact descriptions are in `research/ARC3_EXPERIMENT_PLATFORM.md`.

It adds:

- locked `public_full`, `stable_screen`, `hard_tail`, and `parametric_25`
  panels;
- a new fixed-seed parametric environment at
  `external/parametric_env_seed10000/`;
- strict prediction parsing and frame grading;
- batch truncation at the first prediction miss;
- queryable event, animation, crop, pixel, and PNG evidence;
- controller-owned verified/assumed/refuted memory with goal hypotheses;
- repeated-pass planning and game-cluster paired bootstrap reports;
- a session adapter that links prediction results to evidence IDs and memory.

The platform is model-agnostic and has not been wired into the production
notebook. This is intentional: model-free correctness and scoring logic must
pass before another remote GPU run.

## Score semantics

The evaluator must mirror the competition score formula in
`research/vendor/dprime-src/tufa-arc-agi-framework/src/taaf/game.py`.

The official public documentation states that `human_actions` is the median
human baseline per level after the scoring update, and the per-level cap is
115. Confirm the pinned `arc-agi` version when comparing older runs.

For each completed level:

```text
level_score = min(115, (human_actions / agent_actions)^2 * 100)
```

Incomplete levels receive zero. The final score is a level-index-weighted sum,
normalized by all level weights and capped by the weights of the levels that
were actually completed:

```text
score = total(weight_l * level_score_l) / total(weight_l)
cap   = total(weight_l for completed l) / total(weight_l) * 100
final = min(score, cap)
```

Consequences:

- completing a deeper level is usually worth more than polishing an early one;
- a minor action-efficiency gain cannot compensate for losing a completion;
- action regressions matter quadratically within completed levels;
- the evaluator must report completed levels and score together, never score
  alone.

## Current evidence and limits

Available locally:

- 25 public game environments with exact transition code;
- 100 aggregate public trajectories from four passes over those games;
- complete event logs for `ft09` and `wa30` from the private v3-v6 runs;
- benchmark summaries containing action, token, level, and wall-clock data;
- future v7 artifacts, to be used once as an external-concurrency calibration.
- a public Tufa Duck example with 25 games x 20 passes, 500 complete event logs,
  transcripts, prompts, and a 16.5 MiB benchmark;
- CC0 public SFT trajectories and offline evaluation logs for small pilot work.
- a 25-session CC BY 4.0 Kaggle GT Replays fallback, containing one continuous
  human session per public game and in-session resets; the official 342-replay
  corpus remains the preferred source;
- one Apache-2.0 current-family 25-game, one-pass benchmark with histories,
  prompts, transcripts, and scheduler events.

Known limits:

- `public_audit_100.json` contains per-level action counts, not full action
  sequences, prompts, or per-step model responses;
- the Tufa example is a Qwen3.6-27B-FP8 baseline, not the exact Qwen3.8
  D-prime production stack;
- the local GPU cannot run the exact 96 GiB Qwen/SGLang production stack;
- four public passes came from one shared job, not four independent jobs;
- public-game behavior is not a random sample of hidden games.
- the downloaded GT fallback is not 342 independent replays and is not policy
  training data;
- the fallback action-effect features show no game-disjoint level-progress
  signal (`ROC AUC 0.504`, `AP 0.0138`) and are rejected as a ranker;

## E3 scheduler simulator

`src/arc3_scheduler_sim.py` implements the gate and trim-triggered handover
semantics using measured action, token, and context-growth rates. It loads v7
request/action artifacts, compares FIFO, D-prime, and full-concurrency
counterfactuals, and reports starvation, trims, active time, and a
leave-one-game-out public completion-risk proxy.

The simulator is a rejection and coverage instrument, not a leaderboard model.
Its results must not be described as RHAE or as evidence that one scheduler
will score higher on hidden games.

Therefore, local measurements cannot prove the final hidden score. They can
prove code correctness, score-direction consistency, paired improvements,
stability, and the absence of obvious tail regressions.

## Evidence tiers

### E0: static and unit checks

Score formula, action validation, state transitions, timeout handling, output
schema, and deterministic policy tests.

### E1: exact event replay

Replay recorded actions and transition states through the evaluator and policy
layer. This is exact only for behavior that does not depend on a new model
response, such as stopping, accounting, artifact writing, and some scheduler
decisions.

### E2: public-environment counterfactual evaluation

Run a local surrogate model against the 25 exact public environments. Fix
game order, model revision, decoding parameters, concurrency, and runtime
contract. This tests the integrated loop and game-disjoint generalization, but
it is not the production model.

Public game source exposes privileges that the graded gateway does not:
`copy.deepcopy(game)`, concrete legal click coordinates from
`_get_valid_actions()`, and baseline action counts. The evaluator must run a
hidden-parity mode that withholds all three from the agent. Results from runs
that use them are upper bounds only.

### E3: event-level scheduler simulation

Replay observed token/action service times and state transitions to compare
budget allocation, starvation, prioritization, and stopping policies. This is
the main environment for scheduler experiments under the current compute split.

### E4: minimal remote dev verification

Use only for exact remote model loading, GPU/runtime compatibility,
continuous-batching behavior, and final artifact generation. It is not an
online A/B laboratory.

## Evaluation design

### Paired comparisons

- Compare variants on the same games, seeds, starting states, model revision,
  concurrency, and runtime budget.
- Change one mechanism at a time.
- Pair at the game-level first, then aggregate. Never compare two unrelated
  leaderboard runs.
- Pre-register the primary metric, minimum detectable effect (MDE), and kill
  condition before running.

### Game-level holdout

- Use game-disjoint folds for any learned scheduler, prompt selector, verifier,
  or fine-tuned policy.
- Fit on training games only and choose checkpoints on held-out games.
- Report leave-one-game-out or five game folds, not random trajectory splits.
- Keep a locked hard-game cohort and a locked previously-solved cohort.

### Replicate and strata reporting

For each variant report:

- mean and median paired RHAE delta;
- game-cluster bootstrap 95% confidence interval;
- net completed-level delta;
- per-pass score, completed levels, wins, actions, tokens, and wall clock;
- score variance across repeated passes;
- results on always-solved, never-solved, and volatile game cohorts;
- worst-decile game regression;
- token and action cost per additional completed level.

Always report coverage: how many of 25 games clear at least one level, how many
reach each deeper level, and how many produce a zero score. A mean without
coverage can turn 23 zeros and one working game into a misleading positive.

Wall-clock truncation invalidates a paired result. It must not be silently
averaged as a normal completion.

Capture every active intervention flag and configuration value in the artifact.
An untracked flag makes two nominally identical experiments unattributable.

The existing public four-pass data has a median within-game score standard
deviation of about `11.39`, while the four aggregate pass means differ by only
about `1.87`. A headline mean without game-level dispersion is therefore not an
acceptable result.

The public Tufa 25 x 20 example gives a larger calibration set. Within-job
resampling against the full 20-pass game mean gives rank correlation `0.880`
for 4 passes, `0.921` for 8 passes, and `0.957` for a 20-pass resample. This is
optimistic for cross-job variance, but it supports using 4 passes for coarse
screening and at least 8 passes for a serious finalist. Use 16-20 passes when
the expected gain is near the noise floor.

## Promotion gates

These are provisional gates for the current public panel. They must be
recalibrated after at least three comparable local/remote observations, but
they may not be loosened after seeing a result.

A policy is a screening candidate only if:

1. paired mean RHAE improves by at least `+1.0`;
2. total completed levels do not decrease;
3. the game-cluster bootstrap lower bound is above zero, or the effect repeats
   in at least four of five game folds;
4. the direction is not driven by one game or one pass;
5. no always-solved game loses more than one of four replicates;
6. the gain survives the locked hard-game cohort without increasing average
   tokens per completed level by more than 10%.

Completed levels are a mandatory safety and support endpoint, but they are not
an alternate promotion route around the RHAE gate.

Screening uses the full 25-game panel or the fixed 17-game tune split, not a
four-game subset. A fixed eight-game holdout should never be redrawn after
seeing a disappointing result.

A model or fine-tuning candidate additionally requires:

1. game-disjoint training and checkpoint selection;
2. at least three paired seeds or passes;
3. positive direction on both a held-out game fold and the full public panel;
4. improvement in completed levels or repeatable pass rate, not only a lower
   training loss;
5. a recorded checkpoint hash and reproducible inference configuration.

If the observed effect is smaller than the measured paired noise, the result is
inconclusive. It must not be sent online merely to break the tie.

### Sample-size calibration

Public same-code pseudo A/B over the 25-game x 20-pass corpus estimates the
four-pass, nine-game `stable_screen` behavior:

- score-gate false-positive rate: `2.4%`;
- power at a uniform true `+1.0` effect: `48.1%`;
- power at a uniform true `+2.0` effect: `83.6%`;
- completed-level gate false-positive rate: `4.6%`;
- score-or-level entry false-positive rate: `5.8%`.

The `+1.0` RHAE threshold is therefore a conservative promotion margin, not an
80%-power MDE. A true one-point effect is expected to miss screening about half
the time. That miss may motivate a separately pre-registered confirmation run,
but cannot justify lowering the threshold, adding passes, or entering Stage 2
after observing the result. See
`research/ARC3_MATCHED_ARM_POWER_AUDIT_20261025.md`.

## Online calibration

Record every remote dev observation as one row:

```text
candidate / local_proxy / local_delta / remote_score / remote_levels
/ remote_variance / runtime / tokens / pass_fail_question / decision
```

Until sign agreement and rank correlation are demonstrated over at least three
comparable observations:

- remote runs may validate integration and absolute viability;
- they may not select between close candidates;
- a remote improvement with no supporting local mechanism is treated as
  variance, not evidence.

After calibration, update the local contract with the observed mapping error,
not with leaderboard-specific exceptions.

## Private-edge priorities

Private advantage must come from an empirically verified mechanism, not from
code obscurity alone. The highest-value local directions are:

1. a game-disjoint learned scheduler or stopping model based on observable
   progress, tokens, actions, and repeated-state signals;
2. a fine-tuned local planner/action policy that improves held-out completion
   or pass stability;
3. a verifier or reranker for action batches that reduces confirmed cycle and
   no-op risk;
4. inference-side context management and per-level recovery that improves
   completion without changing the model family.

Each direction must be tested against the same frozen baseline and accepted
only through the gates above.

## Immediate implementation work

1. Completed: define the v7/public event-rate schema used by the scheduler
   simulator; retain raw artifacts for future trajectory-aware extension.
2. Completed: implement the exact RHAE component accounting and unit tests against the
   official formula.
3. Completed: build paired evaluation reports with game-cluster bootstrap intervals and
   locked cohorts.
4. Completed: replay v7 rates through the event-level scheduler simulator.
5. Completed: use v7 only as calibration and hard-tail evidence; the detailed
   result is in `SCHEDULER_SIM_V7.md`.
6. Completed: add prediction gates, queryable visual evidence, layered memory,
   fixed panels, and repeated-pass management in `src/arc3_lab/`.
7. Next: produce an adapter for the production TAAF harness so the controller
   can enforce predictions during actual model runs.
