# ARC-AGI-3 Next Improvement Plan

Recorded:

- UTC: `2026-10-25T06:45:00Z`
- UTC+8: `2026-10-25T14:45:00+08:00`

## Decision

The next round should not add another pointwise ranker or another scheduler
formula. Those two families are locally saturated. The highest-value remaining
work is:

1. turn the measured click tolerance into a two-stage semantic-region tool;
2. score probes by expected information gain instead of generic uncertainty;
3. make batch barriers and HUD state masks conditional on observed phase;
4. add disciplined online Bayesian calibration;
5. test adaptive fork/retry timing and speculative UNDO branches.

This document is a plan. It does not authorize remote dev, kernel push,
submission, polling, or training.

## Fact base

- Confirmed scored baseline: memory-v3 `30.23`.
- Current best local arm: deterministic epistemic lean.
- New remote score: not measured.
- Seven-plan coverage: 64 mechanisms, with only hidden-environment questions
  still unresolved.
- Exact public route oracle: `985/985` checkpoint actions reconstructed, but
  public games do not count toward the hidden leaderboard.
- Click candidate problem: unranked 4px region anchors cover `91.21%` of route
  clicks within Manhattan distance 2, while effect-model top5 covers only
  `19.23%`.
- Goal/probe problem: roles and competing goals exist, but no explicit
  information-gain objective chooses the next probe.
- Temporal-state problem: repeated exact state/action pairs had only about
  `54.2%` effect consistency, showing omitted temporal/HUD phase.
- Barrier problem: public batches contain productive continuations and
  completion opportunities after unproductive-looking steps, so a static
  HUD-only barrier is safe but not necessarily optimal.

## Cross-case evidence

- `lux-ai-season-3`: 4/4 top teams explicitly estimated unobserved mechanics;
  one team switched policy only after parameter confidence rose. Transfer:
  estimate current-game phase/goal parameters and switch advice after support
  is sufficient. This is strong structural evidence, but not ARC3 score
  evidence.
- `maze-crawler`: the winner used one interpretable scoring function and
  precise timing instead of a larger policy. Transfer: put complexity into
  candidate/region scoring and timing, not into another opaque action model.
- `online-learning` cases (Jane Street and Optiver): online updates helped, but
  with bounded recency windows and repeated validation. Transfer: use a
  shrunken local action posterior, not unrestricted online gradients.
- `action masking/conflict cancellation` from Lux S2: hard masks are effective
  when invalidity is known. Transfer: only mask actions invalid in the exact
  observable state/phase; keep reversible overrides for hidden state.
- `Agent schema/budget`: agents often fail on schema and budget management.
  Transfer: scene-conditioned tool exposure and token/latency budgets are part
  of score.

## Ranked directions

| Priority | Direction | Expected gain | Local evaluability | Hidden risk | Cost |
|---|---|---:|---:|---:|---:|
| P0 | Two-stage semantic click regions | High | High | Medium | 1–2d |
| P0 | Expected-information-gain probe controller | High | Medium | Medium | 1–2d |
| P0 | State-conditioned barrier and HUD phase | Medium-high | High | Low-medium | 0.5–1d |
| P1 | Online Bayesian effect calibration | Medium | High | Low | 0.5–1d |
| P1 | Adaptive early-fork/retry timing | Medium | High | Medium | 0.5–1d |
| P1 | Scene-conditioned context/tool budget | Medium | High | Low | 0.5–1d |
| P2 | UNDO-backed speculative branch | Unknown/high variance | High | High | 1–2d |

## 1. Two-stage semantic click regions

### Hypothesis

Let the goal model choose a semantic region, then let deterministic code expand
that region into a small legal point set. This should outperform a pointwise
ranker while preserving the measured click tolerance.

### Why previous work was not maximal

H27 expanded candidate recall but asked an immediate-effect ranker to select
exact points. It discarded goal information and reduced within-2 recall from
`91.21%` to `20.88%`.

### Proposed mechanism

```text
visible board
  -> deterministic semantic regions:
       component clusters
       enclosed background pockets
       interior grid cells
       border/HUD bands
       previous-click neighborhood
  -> compact region map for the model
  -> model selects a region using the current goal hypothesis
  -> deterministic expander returns 2-5 legal points inside that region
  -> scored model chooses the exact action
```

The region map must not expose route-future coordinates or game ID.

### Falsifiable local experiment

- Region recall: target belongs to exactly one returned region.
- Region precision: number of candidate regions before expansion.
- Region-to-point recall at distances 0/1/2.
- Tool latency under 10 seconds.
- Compare:
  1. current component centers;
  2. model-ranked expanded points;
  3. goal-facing regions + deterministic expansion.

### Kill

- expanded region contains the route target within distance 2 in fewer than
  `85%` of states;
- requires more than 8 regions or more than 5 expanded points;
- median tool latency exceeds 5 seconds;
- complete-engine policy loses net levels.

## 2. Expected-information-gain probe controller

### Hypothesis

Choose a probe because it discriminates the leading goal hypotheses, not
because the current action has high immediate-effect probability.

### Why previous work was not maximal

The current `goal_hypotheses()` keeps competing explanations, but the probe
ranking is still heuristic: stable continuation, mixed effect, inferred
direction, then untried action. It does not estimate how much an observation
would reduce goal uncertainty.

### Proposed mechanism

For each bounded candidate probe `a`:

```text
information_gain(a)
  = entropy(current goal distribution)
  - expected entropy(goal distribution | predicted observation of a)

probe_utility(a)
  = information_gain(a)
  + progress_prior(a)
  - action_cost(a)
  - irreversible_risk(a)
```

Use deterministic observable outcome classes:

```text
noop / HUD-only / local control / object-target / global transform / level-up
```

Do not require the model to emit a full probability table. The tool can expose
the top probes with the two hypotheses they separate.

### Falsifiable local experiment

- Reconstruct role/goal alternatives on public route checkpoints.
- Compare heuristic probe ranking with information-gain ranking.
- Measure expected entropy reduction and route-next-state hit.
- Require improvement on held-out games and hard-tail strata.

### Kill

- no `+0.03` held-out probe utility;
- information gain is higher while completed-level proxy falls;
- uncertain goals cause repeated probes without progress;
- model ignores the tool or calls it more than twice per level.

## 3. State-conditioned barrier and dynamic HUD phase

### Hypothesis

The current global `hud_only` queue barrier and two-pixel HUD mask are too
coarse. A per-episode HUD mask and phase-aware barrier can save more useless
actions without sacrificing productive batch continuations.

### Evidence

- Exact state/action repeats are only about `54.2%` consistent because temporal
  phase is omitted.
- Same-action repeats after HUD-only effects rarely changed gameplay in the
  observed traces.
- Some productive multi-action batches contain intermediate no-op/HUD effects,
  so globally breaking every such batch is not optimal.

### Proposed mechanism

Maintain a dynamic mask built from:

- cells whose only changes occur near animation/action boundaries;
- stable outer/telemetry regions;
- recurring counter/timer deltas;
- interior changes that ever affect a level or role.

Barrier decision:

```text
stop if predicted next observation is invalidated by current phase
otherwise continue, even after one HUD-only step
```

### Falsifiable local experiment

Replay all public multi-action batches and compare:

1. no barrier;
2. current HUD-only barrier;
3. phase-aware barrier;
4. exact no-op plus stale-phase barrier.

Primary checks: saved actions, missed level completions, lookup consistency,
state-hash collision rate.

### Kill

- any recovered completion is lost with six or more action-saving events;
- phase-aware state hash improves lookup but not complete-game proxy;
- gameplay pixels are ever classified as HUD without override.

## 4. Online Bayesian effect calibration

### Hypothesis

A shared cross-game prior plus a shrunken per-game posterior will outperform
global lookup after 8–32 observations in a new game.

### Why previous work was not maximal

The current table stores counts but does not form a calibrated posterior with
recency, conflict, or trust-region shrinkage.

### Proposed model

Use a Beta/Dirichlet posterior:

```text
p_game(effect | action)
  = shrink(global_prior(effect | action),
           observed_game_counts(effect, action),
           recency_weights)
```

Apply a hard trust region:

- minimum support before changing ranking;
- decay on contradiction;
- reset level-specific counts on level transition;
- no gradient update of the foundation model.

### Falsifiable local experiment

- walk-forward replay within each public game;
- first 8–32 transitions used only for adaptation;
- compare Brier score, log loss, effect accuracy, and route rank after the
  adaptation point.

### Kill

- no Brier/log-loss improvement over the current hierarchical lookup;
- gains disappear after level transition;
- posterior requires more than 32 observations;
- top-1 improves while complete-game proxy regresses.

## 5. Adaptive early-fork and retry timing

### Hypothesis

Static fork at 8 actions and retry at 140 actions are good averages, but the
trigger should depend on early observable behavior.

### Candidate observable triggers

- action diversity in the first 8 actions;
- no-op/HUD-only ratio;
- whether the first role hypothesis remained unchanged;
- number of novel gameplay states;
- predicted goal entropy after the first probe;
- action count versus per-game/horizon budget.

### Proposed policy

- fork earlier only when the first 8 actions show low novelty and a dominant
  repeated operator;
- retain the 8-action fork as universal fallback;
- retry before 140 only with no-op/HUD evidence and low completion hazard;
- cap one fork and one retry per game.

### Falsifiable local experiment

Use the existing Tufa 25x20 corpus and exact public route data:

- compare static offset 8;
- state-conditioned offset 4/8;
- retry thresholds 100/120/140 conditioned on no-progress evidence.

### Kill

- no increase over static level-1 coverage proxy;
- early triggers increase actions by more than 10%;
- any completed-level proxy regression;
- trigger selection depends on game identity.

## 6. Scene-conditioned context and tool budget

### Hypothesis

Solved-level memory, playbook facts, current goal hypotheses, tool outputs, and
the default nine-tool bundle can duplicate or overexpose information. A
relevance-ranked compact handoff should reduce token cost and context loss.

### Proposed mechanism

- assign each memory item an evidence ID and source type;
- deduplicate semantic claims by object/action/effect key;
- rank by current goal, level, recency, and contradiction status;
- cap raw trace tails when a verified compact rule exists;
- discard unverified failed plans after a level transition;
- preserve exact evidence pointers rather than repeated prose.
- expose route-specific tool bundles while retaining a universal fallback.

Suggested tool bundles:

| Scene | Tools |
|---|---|
| early bootstrap | roles, candidates, supervisor |
| control navigation | roles, lookup, forecasts, local candidates |
| click/pointer | region map, click candidates, history search |
| global transform | delta history, world-model verifier, supervisor |
| recovery | supervisor, contradiction history, retry policy |

### Falsifiable local experiment

- token accounting over existing public event/request logs;
- duplicate-claim and stale-fact rate;
- evidence retrieval recall before/after compression;
- context drain simulation.

### Kill

- less than `20%` prompt-token reduction;
- any verified evidence pointer is lost;
- retrieval recall falls below `95%`;
- model tool-call count increases;
- a required tool is unavailable when its scene first appears.

## 7. UNDO-backed speculative branch

### Hypothesis

At a high-uncertainty checkpoint, pay for one exploratory action, observe it,
and use UNDO when it contradicts the active goal; then select the second-best
candidate from the restored state.

### Why it is underexplored

Current runtime allows UNDO only for confirmed adverse transitions. It has not
been used as a controlled hypothesis test.

### Safety conditions

- UNDO must be currently legal;
- the pre-action frame hash must be known;
- one branch only per level;
- never chain speculative UNDO actions;
- abort if state restoration is not exact;
- preserve a no-UNDO fallback.

### Falsifiable local experiment

On public engines:

- measure UNDO availability;
- verify exact frame restoration;
- compare one scratch action + UNDO with continuing the heuristic;
- charge both actions in the score proxy.

### Kill

- less than `95%` exact restoration;
- speculative branch costs more actions than saved;
- branch changes hidden temporal state despite visible restoration;
- no held-out completion gain.

## Recommended execution order

### Wave 1: no-model local audits

1. semantic-region recall tool;
2. dynamic HUD/phase masks and state-hash audit;
3. online Bayesian walk-forward audit;
4. context deduplication and route-specific tool-budget audit over existing logs.

These can all be evaluated locally without the scored Qwen model.

### Wave 2: policy/tool integration

5. expected-information-gain probe tool;
6. adaptive fork/retry timing;
7. speculative UNDO pilot.

Each change gets an independent switch and a mock integration test.

### Wave 3: remote comparison

Only after wave 1 and wave 2 pass local gates:

```text
control
vs deterministic_lean
vs one mechanism at a time
```

Do not combine two score-bearing mechanisms in one remote run.

## Promotion gates

- primary hidden proxy: completed levels and full-game RHAE;
- candidate recall gate must pass before reranker work;
- complete-engine local gate must show positive net levels;
- no game may lose two or more levels;
- no coverage, timeout, artifact, or tool-latency regression;
- remote dev requires explicit approval, one arm at a time.

## Explicitly deprioritized

- another pointwise click heatmap;
- another learned next-action classifier;
- another static scheduler formula;
- more prompt instructions without an information-gain or dedup mechanism;
- large-scale RL or foundation-model pretraining.
