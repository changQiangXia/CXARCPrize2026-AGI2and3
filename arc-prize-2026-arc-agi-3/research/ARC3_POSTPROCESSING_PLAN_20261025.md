# ARC-AGI-3 Post-processing Plan

Recorded:

- UTC: `2026-10-25T03:33:40Z`
- UTC+8: `2026-10-25T11:33:40+08:00`

Scope: runtime post-processing for ARC-AGI-3 action selection, trajectory
control, context handoff, game scheduling, stopping, and submission-artifact
safety. This document records the discussion and a proposed experiment plan. It
does not authorize model training, a remote dev run, a kernel push, or a
competition submission.

## Objective

The final score is calculated by the host from the agent's run. ARC-AGI-3 does
not permit a static post-processing step that rewrites a set of predictions
after the fact.

Therefore, useful post-processing must happen before or during execution:

- before an action is committed;
- after an action or batch produces an observed effect;
- at context-trim and level boundaries;
- while allocating game slots and remaining time;
- while writing the final artifact.

The primary objective is completed levels and complete-game RHAE. Action
efficiency matters only after a level is completed. A post-processor must not
trade a meaningful chance of completion for a small action-count saving.

## Existing baseline capabilities

The current Franzen/Duck-family baseline already includes:

- Action7/UNDO exposure;
- no-op batch blocking;
- stale-state blocking;
- animation and frame-difference support;
- persistent Python functions;
- context trimming and priority scheduling;
- solved-level memory in the current memory candidate;
- a long per-game runtime cap and a global watchdog.

These are baseline capabilities and must not be counted again as new candidate
gains.

## Local trajectory evidence

The post-processing plan also considered the following local artifacts:

- `research/POSTPROCESS_AUDIT.md`
- `research/WA30_POSTPROCESS_AUDIT.json`
- `research/WA30_V5_POSTPROCESS_AUDIT.json`
- `research/WA30_V6_POSTPROCESS_AUDIT.json`
- `research/DEV_RUN_v4.md`
- `research/DEV_RUN_v5.md`
- `research/DEV_RUN_v6.md`
- `research/DEV_RUN_v8.md`
- `research/DEV_RUN_v9.md`
- `research/SCHEDULER_SIM_V7.md`
- `research/PRVSIYAN_ACTION7_SHADOW_AUDIT_20261024.md`

### Public 100-trajectory post-processing audit

- `25` public games, four passes each, mean RHAE `46.493`;
- `417` completed level segments and `67` incomplete final-level tails;
- `40/67` incomplete tails were completed by another pass;
- action count separated incomplete tails from completed segments with AUC
  `0.820`;
- action/human-baseline ratio had AUC only `0.531`, so human-relative action
  thresholds are not a useful general stagnation signal;
- selected soft/hard action thresholds were `120/180`;
- at `120` actions, 14 incomplete tails triggered but 9 completed levels also
  alarmed (`2.2%` completed-level alarm rate);
- at `180` actions, 3 incomplete tails triggered and 3 completed levels
  alarmed (`0.7%`).

These are early-warning thresholds, not hard-stop rules.

### Private stagnation experiments

- v4 tested a stagnation batch limiter, but every `wa30` level-2 call had
  `batch_size=1`, so shortening a batch was inert.
- v5 tested a single no-action re-grounding request and reached 2/9 levels on
  one run.
- v6 fixed the action-counter issue and fired the soft checkpoint correctly,
  but `wa30` returned to 1/9 levels.
- The v5 improvement was therefore not reproduced and cannot justify making
  re-grounding a default policy.
- A generic cycle breaker is also unsupported: completed levels can contain
  persistent cycles. Only cycles with no gameplay novelty and no progress are
  plausible recovery triggers.

### Additional read-only p0 trajectory audit

A read-only audit of the 25 public pass-0 event streams from
`external/tufa_duck_example_run/events/` covered:

- `3,720` action events;
- `17` level completions;
- `519` direct no-ops;
- `514` multi-action batches containing `3,161` action events;
- no level completion occurred in the middle of a multi-action batch; all
  completions occurred at the batch/model-turn boundary.

Observed no-op/HUD effects:

- outer-two-pixel-only changes are used as a diagnostic proxy for HUD/border
  changes, not as an exact hidden-game HUD detector;
- `689` action events changed only the outer two-pixel border;
- `517` action events were exact board no-ops;
- `129/514` multi-action batches contained at least one no-op;
- only `1/129` no-op-containing multi-action batches ended in level completion,
  versus `12/385` batches without no-op;
- `680` action events followed the first no-op inside the same multi-action
  batch, so a turn-scoped no-op latch could remove a large amount of repeated
  work.

Action choice after an unproductive effect:

| Last effect | Next action | Count | Next had gameplay change | Next completed a level |
|---|---|---:|---:|---:|
| no-op | same action | 354 | 95 | 0 |
| no-op | different action | 160 | 116 | 1 |
| border-only | same action | 312 | 2 | 0 |
| border-only | different action | 372 | 176 | 1 |

The same-action repeat signal is strong enough to justify an isolated A/B
experiment. It is not sufficient for a permanent global action ban.

Action novelty pilot:

- completed level segments had mean unique interior/gameplay-state rate
  approximately `0.658`;
- incomplete level tails had mean rate approximately `0.508`;
- the segmentation AUC was approximately `0.648`;
- last-20-action novelty AUC was approximately `0.612`.

Novelty is a useful soft signal, not a hard stopping classifier.

## Design principles

1. Prefer conditional state-local rules over global action restrictions.
2. Treat action batches as proposals, not irreversible commitments.
3. Separate no-op, HUD-only, gameplay change, and level completion.
4. Preserve batching when it is productive; do not force all actions to be
   single-step.
5. Do not stop a game solely because it used many actions.
6. Never starve an unstarted game before it receives at least one action.
7. Do not preserve stale coordinates, plans, or action batches across a level
   transition.
8. Use soft priority decay before hard stopping.
9. Keep raw evidence and status artifacts sufficient to diagnose failures.
10. Treat runtime safety as useful only when it protects a real score; it is not
    an RHAE mechanism by itself.

## Proposed execution state machine

Use a five-phase controller:

```text
BOOTSTRAP -> EXPLORE -> EXPLOIT -> RECOVER -> FINALIZE
```

### BOOTSTRAP

Goal: get a real first action from every game.

- execute a valid model-proposed action immediately;
- if the model provides no action before the per-game first-action deadline,
  choose one legal deterministic fallback;
- mark fallback actions as low-information;
- force a fresh observation after the fallback;
- reject actions from the old state after a fallback;
- never reset automatically in this phase.

This is a coverage and zero-score protection mechanism. The v8 `g50t`
zero-action boundary failure and v9's 1800-second recovery support making a real
first action a hard runtime invariant.

### EXPLORE

Use when action effects are unstable or the gameplay state has high novelty.

- allow one-step or small batches;
- prefer untried legal actions when the current action is ineffective;
- allow bounded discriminating probes;
- update the per-game action-effect table;
- do not deprioritize solely because the game has used many actions;
- do not reset based only on action count.

### EXPLOIT

Use when the agent has a stable action-effect model and a productive plan.

- permit normal short batches;
- suppress unnecessary repeated inspection;
- avoid generic probes while progress continues;
- preserve the current plan until contradiction;
- add a batch-boundary check at level transitions and danger states.

The p0 audit supports keeping productive batches: level completion occurred only
at a batch/model-turn boundary, with no level transition occurring in the middle
of a batch.

### RECOVER

Enter only with concrete evidence:

- known same-state action no-op;
- repeated HUD-only effect;
- gameplay cycle without novelty;
- expectation/observed-effect contradiction;
- level stagnation;
- context handoff that dropped essential state;
- death or irreversible adverse transition.

Escalation ladder:

1. ban the exact ineffective action in the current state;
2. choose an untried legal control or a new click candidate;
3. perform one fresh observation;
4. request one narrow contradiction probe;
5. use one explicit plan revision;
6. consider UNDO only for a confirmed adverse transition;
7. use the one-shot level-1 RESET/retry only at its registered threshold.

Do not reset or re-ground on every cycle.

### FINALIZE

Use as the game/global deadline approaches.

- stop opening new exploration branches;
- prefer the most recently productive plan;
- force single-step execution when a batch could cross a cost or termination
  boundary;
- do not start expensive context re-grounding;
- release slots from persistently low-novelty games;
- reserve time for final state flush, artifact writing, and teardown.

## Persistent state-action transposition table

The highest-priority new post-processing mechanism is a bounded per-game
transposition table:

```text
key = (
    level,
    temporal_phase,
    gameplay_state_hash,
    action_signature,
)

value = (
    effect_class,
    observation_count,
    last_seen_action_num,
    gameplay_progress,
    mean_changed_area,
    object_motion_summary,
)
```

Use exact full-state information conservatively because some games are
time-dependent. Either:

- include a small temporal/HUD phase signature in the key; or
- expire a key after state/time changes.

Before an action:

- if the exact key repeatedly produced no-op/HUD-only, mark the action taboo;
- if the key produced a stable gameplay effect, allow/boost it;
- if observations conflict, mark high uncertainty rather than adding a rule;
- if the key is unseen, require bounded exploration.

Clear coordinate/object-specific entries at level changes. Keep only generic
game-level action semantics that have been independently verified.

This table should survive context trimming and be bounded in memory. It is not a
global “never repeat action” rule.

## Same-action embargo after unproductive effect

When an action produces no-op or HUD-only:

```text
block the exact action signature for one decision step
choose the next legal alternative
clear the block after a gameplay-state change or level transition
```

Suggested alternative order:

1. untried legal action in the current state;
2. inferred inverse direction when supported by observed motion;
3. a new/alternate component click target;
4. an action previously effective in a similar object-relative state;
5. no alternative: stop the current batch and request a fresh observation.

Allow one narrowly scoped override for mechanisms known to require repeated
activation, such as a deliberate repeated click, but log it.

This should be tested before persistent transposition-table sophistication:
first as a simple in-turn exact-action latch, then as a cross-turn cache.

## Failure-triggered batch barrier

Do not shorten every batch. Multi-action batches are productive in the public
p0 traces, and v4 showed a batch limiter is inert when the model already emits
`batch_size=1`.

A batch should stop early only if:

- the first action is a no-op/HUD-only and subsequent actions were planned for
  the expected post-action state;
- action effect contradicts the model's stated expectation;
- level/score/death/game-over transition occurs;
- the next action is no longer legal;
- the game enters its final time reserve;
- a state key becomes taboo.

Use a turn-scoped latch, not only per-list truncation. The model can call
`action(...)` multiple times inside one Python snippet; all subsequent action
calls in the same turn must see the latch.

## Plan commitment and evidence-triggered replan

Maintain a compact plan record:

- plan id;
- current goal hypothesis;
- action sequence/macro;
- expected next effect;
- supporting evidence;
- contradiction evidence;
- creation and expiry action numbers.

Do not rebuild the plan merely because:

- a tool call produced no new evidence;
- wording of the rationale changed;
- a single no-op occurred;
- HUD animation changed.

Allow replan when:

- the observed gameplay effect contradicts the plan;
- the same action is proven ineffective in the current state;
- a new object/interaction region appears;
- the level changes or an explicit RESET occurs;
- the plan fails repeatedly across distinct decisions.

This is a hysteresis mechanism. It must be A/B tested because over-commitment to
a wrong plan could hurt recovery.

## Context handoff and memory hygiene

At context trim, persist only a compact semantic checkpoint:

- current verified game rules;
- current goal hypothesis and strongest alternative;
- last meaningful gameplay effect;
- unresolved contradiction;
- last discriminating probe;
- currently forbidden `(state, action)` keys;
- current plan id;
- remaining budget.

Do not carry:

- stale absolute coordinates;
- previous-level object identities;
- long raw tool outputs;
- previous action batches;
- unverified claims without evidence.

After a level transition:

- demote level-specific rules to assumed;
- clear level facts and coordinate caches;
- keep only independently verified game-level action semantics;
- reset phase to EXPLORE.

After RESET:

- verify the visible level-start state;
- retain the failed goal as a counterexample;
- clear action plans and taboos tied to temporal/HUD state unless revalidated.

## Action deadline and analysis circuit breaker

The model should not be allowed to fail a game by analysis-only loops.

Suggested controls:

- every game gets an independent first-action deadline;
- repeated inspections with no new gameplay evidence must be followed by an
  action or a bounded replan;
- as the per-game deadline approaches, reduce the maximum analysis/tool budget;
- when the runtime reports low remaining time, switch to FINALIZE;
- fallback action selection must come only from current legal actions;
- any fallback action invalidates old batches and forces a fresh observation.

This is the runtime circuit-breaker equivalent for ARC3.

## Scheduler and stopping policy

### Coverage-first admission

Every game should receive at least one real action before a slot is monopolized
by long-tail exploration. This avoids unobserved hidden games contributing zero.

### Depth-aware allocation

After initial coverage:

- prioritize games with recent level progress;
- prioritize games with high gameplay novelty;
- keep deeper-level games alive because deeper completions receive more weight;
- lower priority for games with sustained no-op/HUD-only behavior;
- use soft preemption/priority decay rather than hard stopping;
- keep a minimum exploration allowance for a potential comeback.

The current scheduler simulations found D-prime and FIFO approximately neutral
at the full horizon, and a hard level-1 priority floor was neutral by nine
hours. Scheduler changes therefore require matched A/B evidence and should not
be promoted from short-run coverage alone.

### Hazard-based stopping

Estimate completion hazard from observable signals:

- current level action/token spend;
- gameplay novelty rate;
- no-op/HUD-only rate;
- recent progress;
- new-object/interaction evidence;
- historical completion pace.

Low novelty alone is not enough to hard-stop because some incomplete tails still
show high novelty. Use hazard as a slot-priority signal and only stop when the
remaining artifact/deadline reserve is protected.

## UNDO and RESET arbitration

UNDO:

- allowed for a confirmed fatal/adverse transition;
- require a known safe previous state and visible evidence;
- do not spend UNDO on ordinary no-op;
- mark the undone action as temporarily forbidden after returning.

RESET:

- never a generic cycle response;
- only under a pre-registered level rule;
- retain the one-shot level-1 `140`-action retry candidate as a separate A/B;
- after RESET, verify visible-frame restoration and clear stale plans.

## Artifact and fault isolation

These controls do not add RHAE directly, but protect accumulated score.

- write a valid placeholder artifact early;
- write final artifacts atomically through a temporary file and replace;
- persist per-game output independently;
- one failed game must not delete valid results from another game;
- validate schema, row count, required columns, and non-empty content;
- preserve event/request/status artifacts even when the model server fails;
- reserve flush and teardown time before the platform deadline;
- record final artifact hash, candidate version, and generation timestamp;
- fail closed only when no valid artifact exists; preserve partial valid results
  otherwise.

## What not to do

- Do not globally force single-action execution; productive batches are common.
- Do not break every detected cycle.
- Do not treat every no-op as a reason to RESET.
- Do not make re-grounding a default recovery behavior.
- Do not hard-stop solely at 120/180 actions or 80k/160k tokens.
- Do not use human-relative action ratio as a general stagnation threshold.
- Do not auto-UNDO ordinary no-ops.
- Do not carry old action batches across level transitions.
- Do not attempt to rewrite the final score after the host calculates it.
- Do not spend a remote dev/submission slot merely to sample variance.

## Experiment plan

### E-P0: first-action guarantee

Treatment: independent first-action deadline and deterministic legal fallback.

Primary checks:

- zero-action games;
- first-action latency;
- timeout/artifact failures;
- full-game RHAE and completed levels.

This can be evaluated as a reliability control and must not be combined with
score-policy changes.

### E-P1: in-turn no-op/HUD same-action latch

Treatment:

- after no-op/HUD-only, block exact same action for one decision;
- choose a legal alternative or request fresh observation;
- no global batch limit;
- no reset.

Primary metrics:

- completed levels;
- paired mean RHAE;
- no-op/HUD-only count;
- actions per completed level;
- first-action and artifact regressions.

### E-P2: persistent state-action transposition table

Treatment:

- bounded state/action table survives context trim;
- exact known no-op/HUD actions are vetoed;
- stable effective actions can be preferred;
- clear on level transition or temporal invalidation.

### E-P3: phase controller

Treatment:

- BOOTSTRAP/EXPLORE/EXPLOIT/RECOVER/FINALIZE transitions;
- phase-specific probe, batch, and analysis budgets;
- no change to model or serving stack.

### E-P4: coverage-first and soft stopping

Treatment:

- one guaranteed exploration slice per game;
- novelty/progress-aware priority;
- soft priority decay for stagnation;
- endgame time reserve.

Evaluate with the scheduler simulator first, then a matched dev only if local
evidence justifies it.

### Promotion gates

- at least `+1.0` paired mean RHAE;
- at least `+2` net completed levels;
- game-cluster bootstrap lower bound above zero;
- no game loses two or more levels;
- zero timeout/first-action/artifact regressions;
- no gain driven only by one game or pass.

Use four paired passes for screening and eight or more for a serious finalist.
For pure reliability treatments, promotion may be based on eliminating
zero-action/artifact failures even if point-estimate RHAE is neutral.

## Current state

No new training, remote dev, kernel push, or competition submission has been
started from this plan.

The strongest first implementation is the in-turn no-op/HUD same-action latch,
followed by the persistent transposition table. The first-action guarantee is a
separate reliability experiment. Scheduler and hazard-based stopping remain
later, matched-A/B-only hypotheses.
