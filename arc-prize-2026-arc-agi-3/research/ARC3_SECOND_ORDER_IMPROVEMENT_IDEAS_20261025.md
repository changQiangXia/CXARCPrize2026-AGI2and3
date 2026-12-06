# ARC-AGI-3 Second-Order Improvement Ideas

Recorded:

- UTC: `2026-10-25T06:55:00Z`
- UTC+8: `2026-10-25T14:55:00+08:00`

## Why this supplement

The first improvement plan focused mostly on new tools. The saved memory-v3
prompt audit shows the scored base mechanism itself is still under-ablated:

- 10 games;
- 20 rendered memory blocks but only 10 unique blocks;
- memory block mean `4,617.2` characters;
- median `4,544.5`, maximum `5,522`;
- rough maximum token estimate `1,380`;
- max memory block is `2.77x` the 1,991-character lean epistemic prompt.

The memory block contains winning action tails, long reasoning excerpts, and
natural-language rules. Treating them as one mechanism prevents knowing which
part helps and which part creates stale or distracting context.

Component audit over 40 rendered level records:

| Component | Characters | Share |
|---|---:|---:|
| reasoning excerpt | `37,584` | `54.84%` |
| winning action tail | `15,588` | `22.75%` |
| compact rule | `15,358` | `22.41%` |

Reasoning excerpts are the largest component and are capped near 900 characters
in many records. They can contain abandoned alternatives and are the first
candidate for retrieval-on-demand or removal.

Source:

- `research/ARC3_MEMORY_TOKEN_AUDIT.json`
- `src/audit_arc3_memory_blocks.py`

## 1. P0: Factor solved-level memory

### Variants

```text
M0: memory off
M1: winning action tails only
M2: compact rule only
M3: reasoning tail only
M4: action tail + rule
M5: retrieve all three on demand instead of injecting every level
```

### Mechanism

- Action tails encode concrete successful plans.
- Rule text can transfer mechanics but may be stale across changed levels.
- Reasoning excerpts are verbose and often contain abandoned alternatives.
- On-demand retrieval preserves evidence without paying prompt cost every turn.

### Local experiment

- Compute prompt-character and estimated-token totals for each variant on the
  saved 10-game request logs.
- Build a semantic duplicate/staleness audit against subsequent level layouts.
- Replay the memory extractor on all public pass traces.
- Require at least `30%` memory-block reduction for M4/M5 before remote dev.

### Remote experiment

Matched arms in order:

```text
M0 vs M1
M1 vs M4
M4 vs M5
```

Do not combine with epistemic tools in the same score-bearing arm.

### Kill

- memory reduction below `30%`;
- action extraction differs from the verified event stream;
- M4/M5 loses success-game coverage;
- mean paired RHAE falls by more than `0.5` during local proxy gates.

## 2. P0: Goal-predicate synthesis and verification

### Gap

The current world-model verifier validates transition dynamics, but there is no
verified goal predicate. A perfect transition model still cannot decide which
state is useful.

### Mechanism

Have the model propose a small observable predicate:

```text
goal(frame, history) -> bool
```

The runtime tests it against all observed transitions in the current game:

- false before every non-completing action;
- true at every observed level boundary;
- reject predicates satisfied at the initial level frame;
- return the first counterexample when validation fails.

### Candidate predicate family

- target color inside target region;
- component translation to specified relative coordinates;
- matching shape/palette relation;
- all objects satisfy a relation;
- level-specific rule plus a universal fallback.

### Local experiment

Construct a predicate-template benchmark from public route level boundaries.
Measure:

- false-positive rate on non-boundary frames;
- false-negative rate on boundaries;
- counterexample quality;
- candidate-ranking recall toward future route frames.

### Kill

- no predicate reaches zero observed false positives on a held-out game;
- predicate relies on hidden source, game ID, or evaluator state;
- it cannot distinguish boundary from animation/HUD frames;
- candidate ranking improves without route/complete-game proxy.

## 3. P1: Failure-aware memory

### Gap

Memory-v3 stores only successful tails and rules. It does not systematically
remember:

- an action already proven to be a no-op in the current phase;
- a wrong goal hypothesis and its counterexample;
- a branch that caused death/adverse transition;
- a rule fragment invalidated by a later level.

### Mechanism

Add compact negative records:

```text
(phase-aware state key, action signature)
  -> failed effect / counterexample evidence
```

This is not a permanent blacklist. It is a reversible prior with:

- minimum support;
- one-observation override;
- level transition invalidation;
- conflict downgrade to unknown.

### Local experiment

Replay saved events and measure:

- repeated no-op/death opportunities;
- support of negative records;
- false-block rate against eventual successful actions;
- action savings after charging one mandatory override.

### Kill

- fewer than 10 actionable repeated failures across the public panel;
- false-block rate above `5%`;
- any level completion disappears offline;
- negative memory grows without bounding.

## 4. P1: Counterexample-guided world-model repair

### Gap

`validate_world_model` reports mismatches, but the model has no bounded repair
protocol. It can stop after one failed hypothesis.

### Mechanism

Use a maximum-three-round loop:

1. model writes or patches transition function;
2. runtime returns the earliest counterexample;
3. model revises only the smallest rule;
4. accept only after exact replay.

Never let a partially validated model guide paid actions.

### Local experiment

Inject controlled mismatch fixtures:

- no-op;
- one-cell player move;
- reflection;
- animation termination;
- HUD-only transition;
- click/object interaction.

Measure repair success and number of rounds.

### Kill

- median repair requires more than three rounds;
- any mismatch is ignored;
- model function exceeds the sandbox time/memory budget;
- repaired model overfits one transition and fails a held-out transition.

## 5. P1: Verified macro operators

### Gap

Stable motion is currently used as a continuation hint, but the model still
often plans one short action sequence at a time. A validated world model can
generate a prediction-checked macro.

The action-operator audit also shows that action ID alone is not a portable
semantic unit:

- `97.19%` of 3,696 directional transitions have an exact same-shape component
  translation;
- `89.88%` move more than one component;
- 57 of 66 game-action groups have more than one observed primary delta;
- median dominant primary-delta share is only `78.26%`.

Represent `(action ID, motion delta, moved role)` separately from the generic
action name. Source: `research/ARC3_ACTION_OPERATOR_AUDIT.json`.

### Mechanism

For a repeated translation:

```text
direction + expected delta + number of steps
  -> predicted intermediate and final objects
  -> execute one action at a time
  -> abort at the first mismatch
```

The action count does not shrink, but model turns, repeated re-analysis, and
goal drift may shrink.

### Local experiment

- infer macros on public traces from repeated successful same-direction runs;
- reconstruct their intermediate predictions;
- compare heuristic one-step control with macro generation on exact engines;
- report actions, tool calls, tokens, and completion.

### Kill

- macro prediction mismatch above `10%`;
- more actions or failed batches than continuation policy;
- no reduction in model turns/tokens;
- hidden temporal phase makes the delta unstable.

## 6. P2: Cross-level mechanism fingerprint

### Gap

The current memory preserves whole rules and action tails. It does not separate:

- durable game mechanics;
- level-specific layout;
- invalidated assumptions;
- new mechanic introduced at the next level.

### Mechanism

Store each rule as tagged fragments:

```text
action semantics / goal relation / obstacle / HUD / activation
```

On a new level, compare an observable mechanism fingerprint:

- available actions;
- action-effect class;
- object roles;
- new colors/shapes;
- changed global transforms.

Inject only matching fragments and explicitly mark changed ones.

### Local experiment

- diff rules across levels in saved v3 prompts;
- tag fragments manually with deterministic lexical/object cues;
- measure contradiction and stale-fragment rate;
- simulate token savings.

### Kill

- tag extraction is unstable;
- cross-level fragments contradict held-out level evidence;
- no token reduction or retrieval-precision gain.

## 7. P2: Prompt-cache-stable tool profiles

### Gap

Dynamic per-step tool routing can defeat prefix caching. Tool bundles should
change only at stable boundaries.

### Mechanism

- choose a tool profile after the first 2–4 actions;
- retain it for the rest of the level;
- re-evaluate only at level transition, RESET, or strong contradiction;
- always keep a universal fallback profile.

### Local experiment

- replay activation timing over public event traces;
- count system-prompt rewrites;
- measure profile stability and missing-tool events;
- estimate prefix-cache preservation.

### Kill

- profile changes more than once per level on median;
- required tool missing;
- prompt reduction below `20%`;
- route is correlated with game identity rather than observable state.

## Recommended order

### First: scored core

1. ~~memory-factor token audit~~ — completed `2026-10-25T07:06:01Z`
   (`research/ARC3_MEMORY_TOKEN_AUDIT.json`);
2. ~~action-tail vs rule-text local replay~~ — action-tail exact replay
   completed `2026-10-25T07:29:00Z`
   (`research/ARC3_ACTION_TAIL_TRANSFER.json`);
3. ~~failure-aware memory audit~~ — completed `2026-10-25T07:09:32Z`
   (`research/ARC3_FAILURE_MEMORY_AUDIT.json`).

### Second: planning quality

4. goal-predicate synthesis — static-classifier feasibility audit completed
   `2026-10-25T07:42:58Z` and rejected generic visual classification; semantic
   predicate synthesis and observed-boundary verification remain open
   (`research/ARC3_GOAL_BOUNDARY_FEATURES.json`);
5. world-model repair loop;
6. verified macro operators.

### Third: transfer and context

7. mechanism fingerprints;
8. stable tool profiles.

## Important boundary

These are ideas and falsification designs, not authorized changes. No remote
dev, kernel push, submission, Kaggle polling, or training is included.

## Post-audit update

Recorded UTC: `2026-10-25T07:06:01Z`

The memory-factor audit now includes static simulations for M0–M4 plus
100-character and 200-character reasoning suffixes. The 100-character suffix
reduces the mean solved-memory block by `34.5%` (`4,617.2 -> 3,022.4`) while
retaining the end of the model's plan. Full removal of reasoning reduces the
mean by `43.8%`, but has no completion evidence.

A private single-variable candidate has been generated at:

`kaggle_kernels/candidate_duck_memory_r100_fork_retry_frontier_epistemic_lean/`

It retains all rules and action tails and changes only:

```text
ARC3_SLM_REASONING_CHARS=100
```

Static validation passes; the latest full suite passes `298/298` in both the
base Python and isolated Kaggle Python environments. The candidate remains
`local_ready_unmeasured`; the next scientific comparison is R100 versus the
same lean candidate with the original 900-character reasoning cap. No remote
action is authorized.

## Failure-memory post-audit

Recorded UTC: `2026-10-25T07:09:32Z`

The 25-game, 3,720-action pass-0 audit found:

- no-phase repeated failures: `213` groups and `705` potential redundant
  actions, but `99` groups later contained a gameplay success;
- three-transition observable context: `62` groups across `17` games, `303`
  potential redundant actions, and no observed later-success conflict.

Decision: phase-aware failure memory is integrated as a default-off runtime
feature and explicitly enabled in the standalone
`candidate_duck_memory_fork_retry_frontier_epistemic_lean_phasefail` candidate.
The implementation is reversible, has a one-observation override, clears on
level/reset/success contradiction, and stores at most 128 keys. The audit does
not prove hidden-score gain; complete-engine evaluation remains required.

Refreshed UTC: `2026-10-25T07:43:41Z`

An exact-engine one-step counterfactual evaluated all 62 first repeated block
points. The experimental first-ranked recovery hint produced a gameplay-change
rate of `72.6%`, below the `77.2%` random legal-action expectation; the paired
game-bootstrap lower bound was `-16.67` percentage points. Recovery hints are
therefore rejected as the default and remain behind `ARC3_PHASE_FAILURE_HINTS=0`.
Only the phase-aware failure guard is enabled in the standalone candidate.

Artifacts:

- `research/ARC3_PHASE_HINT_COUNTERFACTUAL.json`
- `src/audit_arc3_phase_hint_counterfactual.py`
- `tests/test_audit_arc3_phase_hint_counterfactual.py`

## Action-tail transfer post-audit

Exact replay of 25 public optimal routes produced 158 cross-level transitions
with zero errors. On the 95 transitions whose route-first action is a control:

- previous-tail top1 route match: `26.3%`;
- all-history top1 route match: `40.0%`;
- random control match: `23.9%`;
- previous-tail top3 recall: `74.7%`;
- all-history top3 recall: `80.0%`.

Previous-tail top1 immediate gameplay change beat random by `+2.54` percentage
points, with a game-cluster bootstrap lower bound of `+0.61`. The useful form is
therefore a top3 candidate-set prior, not a forced action. Natural-language rule
transfer remains unverified because it requires model interpretation.

Artifact: `research/ARC3_ACTION_TAIL_TRANSFER.json`.

A local candidate now encodes the supported form:

`kaggle_kernels/candidate_duck_memory_top3prior_fork_retry_frontier_epistemic_lean/`

It appends an all-history top3 control candidate line marked as evidence rather
than a command, while preserving raw action tails. Static validators pass; the
candidate remains unmeasured and requires a paired model run before promotion.
The 30-control support gate is retained. A stronger post-hoc full-agreement
gate is deferred because it leaves only 36 transitions and needs an independent
game-held-out check.

The 30 gate's per-game ungated comparison has top3 recall `6/8/2` W/T/L and
immediate effect `5/11/0`, with `74.7%` transition coverage across 16 games.
This supports retaining the gate without claiming hidden-score gain.

## Goal-boundary feasibility post-audit

A 25-fold leave-one-game-out Logistic audit used 5,502 static frames and 183
real level boundaries. Pooled AUC was `0.556`, mean per-game AUC was `0.593`,
and within-level boundary top1/top3 ranking was `25.7%/47.0%`.

Decision: reject a generic static visual goal classifier. The next justified
step is a model-authored semantic predicate verified exactly against observed
boundary and non-boundary frames.
