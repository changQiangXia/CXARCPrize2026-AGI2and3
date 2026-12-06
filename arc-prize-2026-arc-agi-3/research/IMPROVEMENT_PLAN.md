# ARC-AGI-3 Post-processing Improvement Plan

Evaluation contract: `research/LOCAL_EVALUATION.md`. A change is not a candidate
until its paired result, game-level stability, and hard-tail behavior pass the
local promotion gates.

## Competition card

- Metric: RHAE, based on level completion and action efficiency relative to a
  human baseline.
- Runtime: the Kaggle Code Requirements page (checked 2026-10-22) says CPU/GPU
  Notebook commits are limited to **9 hours**, with internet disabled and an
  automatically generated submission. The user clarified that the actual
  **online scoring run is not governed by the Kaggle platform notebook limit**;
  that 9-hour figure must not be treated as the host-scoring cap. The
  candidate's `532 minutes` per-game solver cap is a candidate-side setting,
  not a platform-derived total.
- Submission: Notebook-only; internet disabled.
- Submission limit: **1 competition submission per day**; up to 2 Final
  Submissions may be selected for judging.
- Current high-score family: Duck/Qwen3.8 with context pruning, action guards,
  and dynamic slot scheduling.
- Model policy: the current candidate is inference-only with fixed weights.
  Fine-tuning from an existing pretrained checkpoint is allowed as a separate
  local, serial experiment; the project does not train a base model from
  scratch.

## Evidence

Predictive-calibration note: the earlier conversational estimate of roughly
28 for an online ARC3 run was too conservative and is withdrawn. It incorrectly
extrapolated the censored 1200/1800-second dev windows to a full host scoring
run. If the original complete notebook lineage is reproducing above 34, the
appropriate prior for an intact full candidate is approximately 34 with a
substantial run-to-run interval, not 28. The D-prime delta still requires a
matched full-run comparison; short dev RHAE (`8.342` over 15 games and `1.863`
on the targeted `g50t` slice) is not a full-score estimate.

From the public 100-trajectory audit:

- Existing mean score: `46.493`.
- Reducing actions by 5% would yield about `+0.43`.
- Reducing actions by 10% would yield about `+0.81`.
- Reducing actions by 20% would yield about `+1.58`.
- Completing one additional level per game would yield about `+7.88`.

From the private v3 dev run:

- The 5-minute `ft09` demo completed 4/6 levels with RHAE `47.62`.
- It used 5, 8, 14, and 24 actions on the four completed levels versus human
  baselines 43, 12, 23, and 28.
- The trace contains 49 board-changing actions and only 2 unchanged-board
  actions in 52 action events.
- The existing no-op guard therefore already limits simple wasted actions.
- All 47.62 points correspond to completion; efficiency has no additional
  headroom on those four levels.

The largest headroom is completion and compute allocation, not polishing action
counts after every step. D-prime already contains no-op, fatal-action,
stale-state, batching, and priority guards, so additional work must target
progress starvation and trajectory divergence.

Offline audit of the public 100-trajectory artifact:

- `417` completed level segments and `67` incomplete final-level tails.
- Absolute action count has AUC `0.820` for separating tails from completed
  levels.
- Human-relative action ratios have AUC only `0.531`.
- The original 240-action soft threshold fires on zero incomplete tails.
- Threshold 120 fires on 14 tails, 8 of which another replicate completed,
  while only 9/417 completed levels reach it.

## Hypotheses

### H0: Exact high-score base control

The NVIDIA Kaggle public scan found that the highest scored source is the
original Franzen scheduler (`34.30`), while the candidate submitted at `25.78`
is a D-prime packaging. The executable harness patch is identical, but the
priority replacement is not neutral: D-prime models have public observations
at `31.54`, `32.61`, `33.55`, `32.59`, and `30.80`. The last two are recent
runs with the exact same priority-cell hash as our candidate. The same exact
cell therefore spans `25.78-32.59` in the current observations.

The next baseline must be the exact archived `dfranzen` source version, with
the same model, dependencies, and hidden-run config. Do not compare against a
headline score or a merely similar fork.

The exact D-prime cell must also be frozen as a second control. Otherwise a
future low result will again conflate scheduler risk with shared-run variance.

### H0b: One-factor public transfer queue

After both exact controls are frozen, test in this order:

1. solved-level memory (`lalalia9` v1, adapted from M85): preserve the
   successful rule and action trace across context drains;
2. level-1 priority floor (Sujan): give fresh games up to 75 actions before
   their priority can collapse;
3. tactical watchdog at actions 18/30/45: only after memory has a paired
   result, because premature resets can destroy trajectories.

Each must have a kill criterion and a per-game trace. A public score from a
different source is a clue, not confirmation.

Memory evidence is still one-run only. The cleanest memory-only fork scored
`31.46`, below the `34.30` base observation, and its next version scored
`0.00`. The D-prime-plus-memory fork remains unscored, and Sujan's `31.93`
combines three changes.

### H0c: Frontier harness evidence, 2026-10-23

The refreshed discussion, notebook, and 2026 research-literature review is in
[`FRONTIER_STRATEGY_20261023.md`](FRONTIER_STRATEGY_20261023.md). The main
change in direction is to optimize for earlier goal-hypothesis correction
rather than more prompt text or scheduler constants.

The next isolated mechanisms are:

1. action-prediction gate: every single step or batch step must carry a
   falsifiable cell/move/region/no-op/level prediction; a mismatch stops the
   remaining batch and stores a counterexample;
2. lossless visual memory with on-demand frame/animation/crop inspection;
3. split memory into verified game rules, current-level facts, open
   hypotheses, and plan; stale facts may be removed rather than appended
   forever;
4. active goal hypotheses that choose discriminating probes from the first
   10-30 actions of a level;
5. exact replay-verified executable rules only when requested or when simpler
   tools have failed.

Do not enable several of these together before each one has a paired result.
Public evidence also shows that increasing active streams from 10 to 14 and
cutting stalled games at 110k tokens both hurt, so those knobs are frozen.

### H1: Cycle-aware batch shortening

- Change: when the recent state history repeats with period 1-4, reduce the
  proposed batch to one action and prefer an untried available action.
- Mechanism: prevents a bad plan from spending a long action batch in a detected
  loop.
- Expected gain: fewer wasted actions and more attempts per level.
- Cost: CPU-only, negligible.
- Paired test: same public games, seeds, runtime, model, and server profile;
  baseline versus guard.
- MDE: at least `+1.0` mean RHAE on the public panel or a 10% reduction in
  wasted actions without lowering completion.
- Kill: score drops by more than `0.5`, or the guard fires on more than 5% of
  successful trajectories.

Updated evidence rejects period 1 as a cycle signal: the v3 trace had two
useful retries immediately after a no-op, at actions 5 and 9. Treating them as
period-1 cycles would have forced unnecessary single steps. H1 is restricted
to periods 2-4, where v3 had no false trigger.

### H2: Stagnation-triggered single-step recovery

- Change: after a configurable number of actions or tokens without a level
  increase, force a one-action probe instead of accepting another long batch.
- Mechanism: restores observation pressure when the model keeps extending a
  stale theory.
- Updated thresholds: soft at 120 actions or 80k tokens; hard at 180 actions or
  160k tokens since the last level completion.
- Expected gain: protection against the long wasted tails seen in public games.
- Cost: CPU-only.
- Paired test: four public replicates per game with and without the policy.
- Promotion margin: at least `+1.0` mean RHAE. Completed-level gains are
  supporting evidence and cannot bypass the score gate.
- Kill: it reduces successful games or adds score variance without improving
  mean score.

### H3: Evidence-weighted scheduler decay

- Change: multiply a game's slot priority by `0.8` after a new no-op, `0.7`
  after a confirmed short cycle, and `0.4-0.65` after soft/hard stagnation.
- Mechanism: move scarce model slots from unproductive games to games whose last
  level transition is recent.
- Expected gain: higher completed-level count per GPU hour.
- Cost: CPU-only and reversible with one switch.
- Paired test: identical model/server configuration; compare per-game completed
  levels and tokens per completion.
- MDE: at least one additional level on the public panel and at least 10% fewer
  tokens per completion.
- Kill: harder games are starved and total completed levels fall.

### H4: Fresh-recovery after guard activation

- Change: after a known-noop or known-fatal guard fires, require a one-action
  observation before allowing a multi-action batch.
- Mechanism: breaks the harness/model feedback loop where the model resubmits
  the same previously rejected plan.
- Expected gain: fewer repeated guard firings and faster re-planning.
- Cost: CPU-only.
- Paired test: count guard firings, repeated plans, and level completions.
- MDE: 20% fewer repeated guard firings with no completion regression.
- Kill: it delays successful batches without reducing repeated refusals.

## Execution order

1. Completed: build a local E3 simulator for slots, actions, generated tokens,
   level risk, context growth, and scheduler priorities from v7 plus public
   trajectories.
2. Completed for the v7 panel: deterministic tests cover handover timing,
   admission, starvation, and goal-risk projection. A full trajectory-aware
   25-game replay remains future work before making a score claim.
3. Treat v7 as a completed throughput/integration baseline, not a D-prime
   scheduler experiment: it reached no context trim, had outer concurrency equal
   to the internal gate, and final environment keys enabled otherwise-disabled
   stagnation guards. Reuse its logs offline rather than repeating this panel.
4. Evaluate H1/H3/H4 in the simulator and reject changes that require an online
   A/B test before producing a clear local advantage.
5. Use a minimal remote dev run only for remaining exact-runtime uncertainty:
   model loading, serving compatibility, patched harness integration, and
   complete artifact generation.
6. Freeze the candidate after local evidence and one minimal online release
   check are complete.

Updated priority:

1. H0 exact `dfranzen` base control and source freeze.
2. H0b solved-level memory.
3. H0b level-1 priority floor.
4. H0b tactical watchdog, only after a memory result.
5. H2/H3/H4 only if the exact control reveals a measurable bottleneck.

## Prototype status

`src/adaptive_postprocess.py` implements the pure decision layer for H1-H3 and
now excludes period-1 false cycles. `src/stagnation_batch_guard.py` implements
the harness-facing H2b batch limiter. The patch
`research/stagnation_batch_guard.patch` applies against the patched D-prime
harness and has passed an isolated replay/import check.

The private v4 candidate exercised H2b on `wa30`. The patch applied, but all
189 level-2 actions were separate one-action calls, so there was no batch to
shorten. The run remained at 1/9 levels with RHAE `2.22`. H2b is killed as a
post-processing fix and its local default is disabled. No hidden submission has
been created.

The v5 one-shot re-grounding run reached 2/9 levels and RHAE `4.26`, but the
v6 confirmation fired at the soft threshold and returned to 1/9 levels and
RHAE `2.22`. The single-run gain is therefore not reproducible. Both
stagnation interventions are opt-in and disabled by default in the local
candidate.

Updated priority after the v4-v6 results:

1. Stop tuning stagnation messages/action counts on one game.
2. Revisit scheduler decay only in a multi-game panel where slots are scarce.
3. Investigate cross-game compute allocation and score variance using replicated
   panels rather than one demo.

### 2026-10-23 next-candidate decision

The next candidate returns to the exact `dfranzen` v1 base (`34.30` public
observation) and changes one policy mechanism only: cache-safe solved-level
memory.

Evidence:

- the public memory-only fork (`lalalia9` v1) scored `31.46`; v2 has
  byte-identical executable cells and a current terminal score of `26.70`.
  The mechanism remains a hypothesis, not a confirmed gain;
- 75/100 public trajectory runs completed at least two levels and provide 324
  level transitions where memory can act;
- a recent exact-base audit observed offline means `47.30` and `48.92` across
  identical 25-game x 2-pass runs, so a single small effect is not measurable;
- recent controlled experiments found that more streams and a 110k-token
  stall cutoff both regressed, so those knobs are excluded.

Implemented candidate:

- `kaggle_kernels/candidate_duck_memory/`;
- exact-base control via `ARC3_SOLVED_LEVEL_MEMORY=0`;
- memory arm via `ARC3_SOLVED_LEVEL_MEMORY=1`;
- no D-prime override, stagnation patch, extra streams, or stall cutoff.

Next mechanisms remain gated:

1. level-1 priority floor only after memory has a paired result;
2. tactical watchdog only after the floor;
3. goal-hypothesis / prediction gate only with an independently observable
   usage rate and a much larger expected effect.

Final public-evidence update:

1. Freeze the official median-human RHAE semantics and official
   `arc-agi`/benchmarking versions in the local evaluator.
2. Treat context retention, prefix-cache behavior, and game scheduling as the
   primary inference levers; they have direct evidence in the Milestone-2
   write-ups.
3. Add general HUD/progress detection so counters and animation-only changes
   do not masquerade as progress.
4. Run a game-disjoint dense-model SFT pilot before attempting MoE fine-tuning
   of Qwen3.8-Flash-Next.
5. Keep prompt-level stagnation additions and game-specific rules in the
   lowest-priority experimental bucket.
6. Separate infrastructure reliability from scoring policy. Input hashes,
   mount-layout fallbacks, startup watchdogs, request timing, and placeholder
   artifact checks can prevent zero-score failures but are not RHAE gains.

## Scheduler simulation result

The E3 simulator
[`src/arc3_scheduler_sim.py`](../src/arc3_scheduler_sim.py) now replays v7's
measured action, token, and context-growth rates through the real 10-slot gate
semantics. Its detailed report is
[`SCHEDULER_SIM_V7.md`](SCHEDULER_SIM_V7.md).

At a 600-second horizon not all sessions start, matching the v7 wave
structure. At 1200 seconds every game starts and the simulation observes
12-13 context trims. After correcting D-prime's non-fresh-first queue
semantics, its projected current-level completion is `12.64` versus FIFO's
`12.69`; this is not a score claim and provides no local evidence of gain.

Decision:

- use a `1200s` dev slice with outer concurrency 15 and internal gate 10;
- ask one release-blocking question: do all sessions start, trim, hand over,
  and finish artifacts under the clean configuration?
- keep D-prime because public evidence supports the mechanism and the local
  simulator confirms its execution semantics, not because it has demonstrated
  a local score gain;
- do not run another 600-second panel, which cannot test the mechanism.

## Submission gate

- All externally visible runs remain development runs until the user explicitly
  approves a competition submission.
- The final candidate must pass the same public-game protocol and produce a
  complete action trajectory.
- No hidden-game metadata, private game source, or human baseline leaks may be
  used.
