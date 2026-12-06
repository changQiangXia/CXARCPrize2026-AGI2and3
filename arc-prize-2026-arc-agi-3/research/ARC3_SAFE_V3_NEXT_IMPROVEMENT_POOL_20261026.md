# ARC3 Safe-v3 Next Improvement Pool

Recorded:

- UTC: `2026-10-25T20:20:00Z`
- UTC+8: `2026-10-26T04:20:00+08:00`

Status: design and experiment pre-registration only. Scoring submission
`57641741` completed at `27.83`; its result is recorded in
`research/SUBMISSION_57641741_ANALYSIS.md`. This document does not authorize
another remote dev run, kernel push, or submission.

The binding next-candidate operating agreement is:

`research/ARC3_NEXT_CANDIDATE_CONSENSUS_20261026.md`

Latest public-area evidence is recorded in:

`research/ARC3_PUBLIC_SCAN_20261026.md`

## 1. Executive decision

The next round should optimize one primary quantity:

```text
expected completed-level score per unit of the fixed 9-hour budget
```

It should not optimize generic "reasoning quality", token throughput, number
of interventions, or public-game average in isolation.

The strongest evidence-backed order is:

1. tighten the local measurement system;
2. improve early level-goal judgment;
3. fix context retention and evidence recall;
4. add confidence-aware action-effect lookup and batch validation;
5. test a score-aware scheduler;
6. only then train a small auxiliary goal/effect model;
7. keep large-model LoRA/RL as a later, deployability-gated branch.

The immediate implementation queue is pre-registered in:

`research/experiments/ARC3_SAFE_V3_NEXT_plan.json`

## 2. Fact base

### 2.1 Current candidate

- scored baseline before this round: `30.23`;
- current candidate: safe v3 no-progress removal;
- matched Stage-0: passed all safety checks;
- Stage-0 mean RHAE: `54.721` versus V3 `49.808`;
- Stage-0 delta: `+4.913`, paired 95% CI `[-7.545, +19.582]`;
- completed levels: `51` versus `47`;
- `ft09`: restored to `6/6`, RHAE `100`;
- maximum single-game level loss: `1`;
- scoring ref: `57641741`, completed at public score `27.83`.

The Stage-0 gain is encouraging but not strong enough to infer a stable hidden
score gain. It has one pass, a CI crossing zero, and four per-game losses.

### 2.2 Metric structure

The official RHAE mechanics imply:

```text
unfinished level = 0
finished level score = min(115, (human_median_actions / agent_actions)^2 * 100)
deeper levels carry greater weight
```

Consequences:

- complete another level is usually worth much more than shaving a few actions
  from an early completed level;
- actions spent after the last level-up earn no direct RHAE;
- a hard token/action cutoff can look efficient while deleting a solvable
  level;
- a scheduler must price completion probability, score depth, and opportunity
  cost, not merely token pace;
- every game should receive at least one real action before prolonged
  exploitation of known productive games.

### 2.3 Noise floor

Public controlled observations:

- the same Franzen notebook produced offline means `47.30` and `48.92`;
- per-game score difference SD was about `24`;
- seven of 25 games differed by more than `20`;
- public copies of the same family have an online mean around `25.77` with SD
  about `3.93`;
- a 10-game one-pass matched panel therefore cannot credibly resolve a small
  policy gain.

Source: discussion `750885`, plus the existing public-copy audit.

Decision:

- use four paired passes for coarse screening;
- use at least eight paired passes for a serious finalist;
- primary gate: paired RHAE, net levels, per-game win/ tie/ loss, and safety;
- never choose a candidate from one lucky public score.

## 3. Public and cross-competition evidence

| Source | Mechanism | Evidence for us | Main caveat |
|---|---|---|---|
| Tufa Duck write-up / discussion `717133` | persistent Python REPL, recent history, world-model note | same base family; proves tool+multimodal loop can play long games | hand-built tools were not automatically beneficial |
| Public controlled study, discussion `743723` | failures diverge in first few moves and defend an early goal | early goal judgment is the primary behavior bottleneck | one model/harness family; small public sample |
| VISTA preprint/code | lossless visual memory, inspection, crop/pixel tools | large reported harness ladder, including lossless memory | newer model and public-train exposure |
| PRO-LONG preprint/code | append-only programmatic history plus retrieval | avoids destructive context loss and supports exact recall | not independently reproduced here |
| Discussion `752191` | summary compaction and note-taking dominate a large harness gap | context strategy may be more valuable than another prompt rule | one run per configuration and an amended run |
| Discussion `750885` | 10 active streams > 14; 110k hard stall cutoff regressed | keep `ARC3_MAX_ACTIVE_STREAMS=10`; use soft priority, not hard stop | hardware/serving confounds |
| Discussion `746295` | lexicon view: 3.4x shorter, but no visible score gain | keep as optional perception diagnostic | only 12% of calls used it; not a score mechanism yet |
| Discussion `739047` | reject-sampled LoRA on winning trajectories reported online lift | adaptation is plausible | author-reported and small data; exact target deployability unresolved |
| Discussion `752014` | 25 optimal routes are a benchmark, not good SFT data | use for replay/lower-bound tests, not coordinate imitation | no failed probes or recovery |
| `lux-ai-season-2-neurips-stage-2` | action masks and conflict cancellation | only hard-mask actions known invalid in current observable state | hidden semantics remain uncertain |
| `maze-crawler` | a strong scoring function plus timing beat heavier policy | simple, interpretable controller can win | no ARC3 metric transfer |
| `lux-ai-season-3` | hidden parameter estimation and opponent diversity | maintain competing hypotheses and schedule exploration | ARC3 has no adversarial opponent |
| `neurogolf-2026` | transaction gate and verified promotion | every candidate must be mechanically replayable | source task is static |

## 4. Failure taxonomy

Every future run should assign each lost/partial game a primary and secondary
code:

| Code | Failure | First-line intervention |
|---|---|---|
| `G1` | wrong early goal hypothesis | multi-hypothesis adjudication |
| `G2` | correct goal, wrong mechanics model | counterexample/world-model repair |
| `P1` | HUD/animation mistaken for progress | dual-stream perception |
| `P2` | meaningful object broken into fragments | object lexicon/relational view |
| `M1` | old rule survives a level transition | scoped memory invalidation |
| `M2` | useful evidence evicted at compaction | structured compaction/pins |
| `A1` | valid action never explored | coverage floor/information gain |
| `A2` | known ineffective action repeated | immediate no-op embargo |
| `A3` | plan too long; state changes mid-batch | prediction-checked batches |
| `S1` | game starved of model turns | scheduler completion value |
| `S2` | productive game prematurely cut | remove hard cutoff/soft decay |
| `R1` | mount/server/runtime failure | runtime hardening |
| `C1` | candidate cannot express output/tool schema | schema validator |

## 5. Pre-registered first six hypotheses

| ID | Hypothesis | MDE | Minimum game wins | Budget |
|---|---|---:|---:|---:|
| `H30-EARLY-GOAL` | early-failure classifier + bounded goal adjudication beats safe v3 | +2.0 RHAE | 6/10 | 24h |
| `H31-COMPACT-PLAYBOOK` | summary compaction + evidence-linked notes beats plain truncation/rule injection | +2.0 RHAE | 6/10 | 18h |
| `H32-LOSSLESS-HISTORY` | bounded lossless history with inspect/retrieve tools helps goal recognition | +2.0 RHAE | 6/10 | 24h |
| `H33-EFFECT-LOOKUP` | confidence-aware effect table + immediate same-action embargo improves productive-action rate | +1.5 RHAE | 6/10 | 18h |
| `H34-HAZARD-SCHEDULER` | completion-hazard/value scheduling beats the current 10-stream scheduler | +2.0 RHAE | 6/10 | 20h |
| `H35-AUX-GOAL-MODEL` | small residual goal/effect model adds after simple deterministic baselines | +2.0 RHAE | 6/10 | 40h |

Universal safety gates:

- no crashed/error/failed/exception game;
- no game loses two levels versus control;
- all games receive at least one real action;
- profile/circuit/telemetry artifacts are complete;
- paired game-cluster bootstrap and per-game win/tie/loss are reported;
- a gain isolated to one game or one pass is rejected.

## 6. Detailed P0 designs

### P0.1 Build a high-resolution evaluation ladder

Why first:

- current evidence has one matched pass;
- public same-code means vary by `1.62` and per-game deltas have SD `24`;
- the daily scoring slot makes false promotion expensive.

Proposed panels:

1. `stable_screen`: 10 games with relatively stable level coverage;
2. `volatile_screen`: 10 games where the same agent flips outcomes;
3. `hard_tail`: games that almost always stop before level 2 or 3;
4. `fresh_coverage`: at least one real action and one level attempt per game;
5. `hidden_parity`: no source code, valid-click oracle, human baseline, or
   environment-state copying.

Stages:

| Stage | Arms | Passes | Purpose |
|---|---|---:|---|
| `S0-safety` | control/treatment | 1 | crash, schema, coverage, catastrophic loss |
| `S1-screen` | control/treatment | 4 | language-model noise screening |
| `S2-confirm` | control/treatment | 8 | promotion candidate |
| `S3-robust` | control/treatment | stratified resample | hard-tail and stable-subset consistency |

Do not reuse the same completed output file as a new pass. Each pass needs a
distinct run ID and action trace.

### P0.2 Early-goal failure predictor and adjudication

Mechanism:

- after actions 4 and 8 of a level, encode action-effect history, state novelty,
  object-role changes, contradiction count, and plan reuse;
- predict whether the current level attempt will eventually complete;
- when failure probability is high and two plausible goals remain, run one
  bounded adjudication turn;
- require two mutually exclusive goals, the observation separating them, and
  one decisive reversible probe;
- return immediately to the normal loop.

Do not:

- reset solely because of action count;
- trigger a generic "try something else" prompt;
- require prediction grammar on every action;
- use game ID, public coordinates, human action counts, or source state.

Offline construction:

- align successful and failed public attempts at shared states;
- label whether the attempt remains on a level-completing branch;
- hold out whole games;
- compare logistic, HistGradientBoosting, and a sequence baseline;
- report AUC, calibration error, action savings, and missed-completion rate.

Kill:

- held-out early-failure AUC below `0.70`;
- calibration error above `0.10`;
- intervention adoption below `50%`;
- any lost stable completion or a game losing two levels;
- less than `+2.0` paired RHAE at the eight-pass confirmation.

### P0.3 Structured compaction and evidence-linked playbook

Mechanism:

```text
INVARIANTS
  rules supported across multiple levels, with evidence IDs

CURRENT LEVEL
  goal candidates, object roles, action effects, open questions

FALSIFIED
  contradicted rules and the transition that falsified them

NEXT TEST
  one bounded discriminating action
```

Rules:

- pin the system prompt, current level, active hypotheses, and unresolved
  contradictions;
- compact older turns into typed facts, not free-form prose;
- store evidence pointers to transition/frame IDs;
- on a level transition, invalidate coordinates and level-specific rules;
- preserve cross-level invariants only when supported by at least two levels;
- if summarization fails or returns empty text, fall back to deterministic
  extraction rather than dropping context.

Instrumentation:

- report memory characters/tokens, compression ratio, facts retained,
  evidence-link coverage, injected but unused facts, and post-reset adoption;
- use a model-visible fact ID and audit whether action code cites or reads it.

Evidence:

- discussion `752191`: removing note-taking cost about `27` points in a narrow
  four-game decomposition;
- public consensus: context retention and compaction are high-leverage;
- this is a preprint/single-run clue, not confirmed ARC3 transfer.

Kill:

- compression introduces unsupported claims;
- stale coordinates survive a level transition;
- the model ignores the playbook in more than half of relevant hard-game turns;
- no eight-pass paired gain.

### P0.4 Bounded lossless history and programmatic retrieval

Mechanism:

- persist every settled frame and animation frame, action, result, effect class,
  object diff, and transition ID;
- inject only the current frame plus compact summaries;
- expose bounded tools:

```text
history.search(...)
inspect_frame(turn, frame=None, crop=None, scale=4)
read_pixels(frame, bbox)
find_transition(action/effect/object/level)
```

Storage policy:

- append-only within a game;
- bounded total bytes and per-tool output;
- no copying the whole history into context;
- exact IDs make claims auditable;
- visual history survives text compaction.

Evidence:

- VISTA reports a large harness ladder and `4x` image scale as a favorable
  token/quality point;
- PRO-LONG reports append-only programmatic memory plus retrieval;
- Tufa explicitly identifies context memory and animation feedback as gaps.

Kill:

- model never calls the tools on hard games;
- inspect latency exceeds 5 seconds;
- storage grows without bound;
- no score gain despite demonstrated tool adoption.

### P0.5 Confidence-aware action-effect table

Mechanism:

- separate keys:

```text
exact gameplay-state hash
object-relation signature
scene/operator class
approximate nearest state
```

- values store effect distribution, support, recency, conflicts, and last
  transition ID;
- use exact lookup only as a soft prior;
- after an immediate no-op or border/HUD-only effect, temporarily embargo the
  identical action under the same phase;
- different action or state novelty clears the embargo;
- a long-lived global blacklist is forbidden.

Evidence:

- public p0 audit: after HUD-only, same-action produced gameplay change in
  `2/312`; different action in `176/372`;
- after no-op, same action in `95/354`; different action in `116/160`;
- exact repeat consistency over long horizons is only `54.2%`, so temporal
  phase must be part of the key.

Kill:

- false-veto rate above `5%`;
- any stable level completion lost;
- no reduction in no-op/HUD actions;
- lookup hit rate rises without RHAE/level gain.

### P0.6 Score-aware completion-hazard scheduler

Mechanism:

At each context handover, estimate:

```text
value(game) =
  P(complete current level by remaining budget)
  * expected marginal RHAE at this depth
  - opportunity cost of another active game
```

Candidate features:

- current depth and total level count;
- actions/tokens since last level-up;
- recent interior novelty;
- contradiction/recovery count;
- expected action cost;
- remaining wall-clock and active slots;
- fresh-game coverage debt.

Policy:

- keep `10` active model streams unless a matched test proves otherwise;
- give every unstarted game at least one valid action;
- use soft priority decay;
- never hard-stop at 110k tokens;
- hand over at context trim or explicit completion/death boundaries.

Evidence:

- discussion `750885`: 14 streams scored `29.90` versus `47.30` at 10;
- hard stall cutoff at 110k scored `38.97` versus baseline average `48.11`;
- current D-prime formula has a large public single-run spread and its local
  full-horizon simulation was approximately neutral.

Kill:

- any fresh game never started;
- stable-subset RHAE falls;
- scheduler improves simulated completion only by overfitting public games;
- no paired gain after eight passes.

### P0.7 Runtime hardening as a score feature

Required invariants:

- model mounts resolve before benchmark starts;
- server health check plus deterministic restart path;
- each game writes its own telemetry path atomically;
- no nonessential write can terminate a game;
- worker `COMPLETE` is not accepted without per-game states;
- visible concise logs for model mount, games started, actions, level-ups,
  context trims, and termination reason;
- final submission artifact is generated even if an optional layer fails.

This is not an RHAE mechanism by itself, but recent public reports include
successful `COMPLETE` runs with `0.00`, short early exits, and model-mount
failures. Runtime reliability protects the score distribution's left tail.

## 7. Complete idea catalog

### A. Goal judgment and search

| ID | Idea | Mechanism | Priority | Status / gate |
|---|---|---|---|---|
| G01 | Two competing goal hypotheses | force mutually exclusive explanations | P0 | H30 |
| G02 | Bayesian belief over goals | update from predicted vs observed effects | P0 | calibrate and log |
| G03 | Early-failure classifier | detect goal lock-in at actions 4/8 | P0 | held-out AUC >= 0.70 |
| G04 | Information-gain probe | choose action separating leading goals | P0 | top-1 probe utility gain |
| G05 | Contradiction checkpoint | intervene only after concrete counterexample | P0 | no generic stall trigger |
| G06 | Goal-predicate synthesis | executable visible predicate validated on all transitions | P1 | zero false positives on replay |
| G07 | Competing-plan critic | compare 2 short plans before action | P1 | only when disagreement high |
| G08 | Shadow-local branch simulation | branch only in exact local engine | P2 | cannot use source state online |
| G09 | Macro-goal template library | transform/collect/reach/align/avoid patterns | P1 | game-agnostic only |
| G10 | Recursive subgoal decomposition | decompose level into atomic observable tests | P1 | cap recursion/depth |
| G11 | Counterexample-guided goal repair | smallest patch to failed goal model | P1 | must improve held-out probe |
| G12 | Final-phase goal lock | exploit best supported plan near deadline | P1 | no new exploration |

### B. Memory, context, and evidence

| ID | Idea | Mechanism | Priority | Status / gate |
|---|---|---|---|---|
| M01 | Evidence-linked playbook | every claim points to transition ID | P0 | H31 |
| M02 | Tiered invariants/level/falsified/open facts | prevent stale-rule propagation | P0 | H31 |
| M03 | Summary compaction with pins | preserve key state under context eviction | P0 | H31 |
| M04 | Lossless frame/transition store | recover visual evidence on demand | P0 | H32 |
| M05 | Programmatic history search | retrieve by action/effect/object/level | P0 | H32 |
| M06 | Negative/failure memory | remember falsified action-goal pairs | P1 | reversible, support-gated |
| M07 | Semantic deduplication | remove repeated near-identical observations | P1 | no lossy removal of rare events |
| M08 | Memory adoption telemetry | measure whether accessed facts affect actions | P0 | tool/fact read markers |
| M09 | Level-scoped invalidation | drop coordinates/local rules on transition | P0 | mandatory safety |
| M10 | Multi-resolution summaries | 1-line current, 5-line level, evidence archive | P1 | prompt token cap |
| M11 | Per-object fact cards | stable identity and observed effects | P1 | identity survival test |
| M12 | Question queue | keep unresolved contradictions ranked | P1 | maximum 3 questions |
| M13 | Compression A/B matrix | truncation vs summary vs typed playbook | P0 | one variable per arm |
| M14 | Human-readable memory snippets | preserve exact code-like facts | P2 | model adoption test |

### C. Perception and tools

| ID | Idea | Mechanism | Priority | Status / gate |
|---|---|---|---|---|
| P01 | HUD/gameplay dual stream | prevent timers from masking state | P0 | phase-hash consistency |
| P02 | Animation timeline | model intermediate frames explicitly | P1 | adverse-animation fixtures |
| P03 | Object lexicon for multicolor sprites | stable object naming | P1 | no score change observed yet |
| P04 | 4x crops and exact pixel read | inspect small mechanisms | P1 | adoption/latency test |
| P05 | Relational object graph | containment/adjacency/alignment cues | P1 | cross-game inductive lift |
| P06 | Dynamic HUD mask | learn per-game stable telemetry zones | P1 | never mask changing goal cells |
| P07 | Counter/timer parser | separate energy/clock from objective | P1 | replay validation |
| P08 | Scene type router | route perception/planning mode by structure | P2 | no game-ID routing |
| P09 | Learned saliency fallback | rank clickable regions | P2 | beat region-recall heuristic |
| P10 | Multi-view current frame | ASCII + 4x image + object code | P1 | measure actual tool use |

### D. Action control, tables, and postprocessing

| ID | Idea | Mechanism | Priority | Status / gate |
|---|---|---|---|---|
| A01 | Exact state-action effect dictionary | cached soft prior | P0 | H33 |
| A02 | Hierarchical key backoff | exact -> object -> scene -> fallback | P0 | false-veto audit |
| A03 | Immediate same-action embargo | avoid repeating no-op/HUD action | P0 | H33 |
| A04 | Hard action-legality mask | remove invalid schema/actions | P0 | hidden-parity safe only |
| A05 | Prediction-checked action batches | stop at first mismatch | P1 | mismatch fixture pass |
| A06 | Semantic-region click expansion | goal region -> 2-5 legal points | P1 | within-2 recall >=85% |
| A07 | Macro-action cache | reuse validated short plans | P1 | invalidated per level/phase |
| A08 | First-action insurance | deterministic legal fallback before deadline | P0 | every game receives action |
| A09 | Cost-aware plan truncation | stop plans exceeding expected value | P1 | no lost completion |
| A10 | Controlled UNDO | only after confirmed adverse reversible action | P2 | model misuse audit |
| A11 | One-shot retry remains conditional | retry only with stagnation evidence | P1 | no generic reset |
| A12 | Batch-size policy by phase | single-step near boundaries; short batches in stable execution | P1 | completion boundary check |
| A13 | Action novelty bonus | explore untried legal action locally | P1 | bounded, decays |
| A14 | Plan contradiction latch | suppress plan after mismatch | P1 | immediate re-ground |

### E. Scheduler, runtime, and budget

| ID | Idea | Mechanism | Priority | Status / gate |
|---|---|---|---|---|
| S01 | Completion-hazard scheduler | allocate by expected score gain | P0 | H34 |
| S02 | Fresh-game coverage floor | one real action for every game | P0 | mandatory |
| S03 | Stable-subset scheduler tuning | avoid volatile-game overfit | P0 | evaluation gate |
| S04 | Keep 10 active streams | avoid KV-cache contention | P0 | public negative at 14 |
| S05 | Dynamic concurrency 8/9/10 | measure throughput-quality curve | P2 | matched test only |
| S06 | Soft priority decay | shift away after weak evidence | P0 | no hard cutoff |
| S07 | Remove token hard stop | protect late-solvable levels | P0 | supported by public failure |
| S08 | Context-handover health | preserve state at slot transfer | P0 | handoff replay test |
| S09 | Server health and restart | avoid 0.00 runtime deaths | P0 | fault injection |
| S10 | Mount preflight and fallback | model source redundancy | P0 | startup probe |
| S11 | Per-game progress manifest | distinguish real play from early exit | P0 | log validation |
| S12 | Deadline-aware finalization | stop opening new branches late | P1 | coverage constraints |

### F. Learning and data

| ID | Idea | Mechanism | Priority | Status / gate |
|---|---|---|---|---|
| D01 | One-step counterfactual dataset | exact alternative actions from restored states | P0 | action-coordinate parity |
| D02 | Shared-state winner/loser contrasts | teach early goal discrimination | P0 | game-level holdout |
| D03 | Unknown masking | do not label untried actions negative | P0 | label audit |
| D04 | Hard-negative mining | distinguish confusable candidates | P1 | false-negative control |
| D05 | Action-consistent augmentation | rotate/palette/translate with coupled actions | P1 | replay equivalence |
| D06 | Targeted synthetic worlds | increase mechanism diversity | P1 | rule/license permission |
| D07 | Trajectory distillation | transfer strong model plans | P2 | game-disjoint gain |
| D08 | Reject-sampled SFT / STaR | learn from self-successes | P2 | exact adapter deployable |
| D09 | Contrastive goal/effect objective | positive vs proven-bad alternatives | P1 | no coordinate leakage |
| D10 | Calibration set | abstain when effect/goal uncertain | P1 | ECE and coverage |
| D11 | Online per-game posterior | adapt effect beliefs without gradients | P1 | shrunken recency window |
| D12 | Synthetic perturbation ladder | train on distractor/HUD/noise variants | P2 | preserve action semantics |
| D13 | Distillation of successful harness traces | compact long reasoning into reusable rules | P2 | no game-specific copying |
| D14 | Small local RL with process rewards | optimize level progress per token/action | P3 | dense validated rewards |

### G. Model architecture

| ID | Idea | Mechanism | Priority | Status / gate |
|---|---|---|---|---|
| N01 | Small candidate cross-attention | score 2-5 candidates against scene | P1 | beat Logistic/LightGBM |
| N02 | Temporal action-effect attention | model recent transition sequence | P1 | held-out game effect gain |
| N03 | Object/relational attention | capture containment/adjacency | P1 | robust to color/layout shifts |
| N04 | HUD/gameplay dual attention | prevent telemetry domination | P1 | mask parity test |
| N05 | Candidate-set self-attention | compare moves rather than classify isolated actions | P1 | listwise gain |
| N06 | Global scratch token | aggregate task state | P2 | small-model ablation |
| N07 | Axial/relative 2D RoPE | spatial position representation | P2 | isolate vs no/1D position |
| N08 | Residual logits over heuristic | safe small correction | P0 | starts near zero |
| N09 | Effect/progress/uncertainty heads | decompose action value | P1 | calibration and score gain |
| N10 | Pointer/click head | select object regions not pixels | P1 | region recall gate |
| N11 | Frozen input adapter | color/object/action embeddings | P2 | parameter/deploy budget |
| N12 | Scene-conditioned expert mix | route attention families | P2 | no game-ID correlation |
| N13 | Quantized CPU fallback | deploy auxiliary model cheaply | P1 | latency <5s |
| N14 | Exact-target LoRA | adapt goal judgment in base model | P3 | 32GiB feasibility and vLLM serving |

## 8. Recommended first three local tracks

### Track A: evaluation and telemetry, 1-2 days

Deliverables:

- fixed stable/volatile/hard-tail game sets;
- four-pass and eight-pass paired harness;
- per-game RHAE recomputation and completion-state validation;
- automatic early-stop/lost-completion alarms;
- failure-code report for every game;
- scheduler and context-handover replay.

Success: no policy change, but the team can distinguish a `+2` RHAE effect
from one-run noise with a declared confidence interval.

### Track B: deterministic runtime gains, 2-3 days

Implement behind separate switches:

- evidence-linked playbook;
- compaction fallback;
- bounded history search/inspection;
- effect lookup and immediate repeat embargo;
- prediction-checked batch mismatch stop;
- first-action insurance;
- server/mount/per-game logging.

Run unit and replay gates before any new remote arm. Reject each component
whose adoption telemetry is zero on the relevant panel.

### Track C: early-goal model, 3-5 days

Build in this order:

1. game-disjoint counterfactual/winner-loser dataset;
2. Logistic or HistGradientBoosting failure/effect baseline;
3. calibrated risk threshold with abstention;
4. two-hypothesis adjudication prompt/tool;
5. only if those work, the small candidate-attention residual model.

Do not begin LoRA/RL before:

- exact target adapter serving is proven;
- game-disjoint data passes the leakage audit;
- the simple model has nonzero held-out completion signal;
- one serial training job fits below 30GiB peak GPU memory.

## 9. Explicit reject/defer list

Do not repeat these unchanged:

| Idea | Evidence | Decision |
|---|---|---|
| generic no-progress probe at 50 actions | caused `ft09 4/6 -> 2/6` | rejected; removed |
| generic persistent-cycle breaker | completed trajectories also contain cycles | rejected |
| hard stall cutoff at 110k tokens | `38.97` vs `48.11` | rejected |
| 14 active model streams | `29.90` vs `47.30` at 10 | rejected |
| consensus/reasoning-discipline prompt stack | at or below baseline in public controlled run | defer |
| higher-resolution image alone | no resolved gain in public controlled run | defer |
| executable world model scaffold by default | often ignored and not better than no-change predictor | defer |
| lexicon view as headline | readable and used, but no visible score gain | diagnostic only |
| optimal-route coordinate SFT | no probes/recovery and coordinate memorization | reject |
| game-ID or public-coordinate routing | non-generalizing and rule-risk | reject |

## 10. Decision sequence

1. Completed: record the user-owned score for `57641741` at `27.83`.
2. Complete Track A before trusting another small A/B.
3. Implement deterministic memory/action tools behind independent switches.
4. Evaluate H31/H32/H33 on recorded traces before remote dev.
5. Build H30 counterfactual data and held-out failure predictor.
6. Run at most two matched remote arms after local gates.
7. Promote only an eight-pass finalist with positive paired RHAE, at least two
   net levels, no two-level game regression, and complete telemetry.
8. Reserve scoring submission for the finalist and the one daily slot.

## 11. Claim boundary

This is a prioritized hypothesis pool, not evidence that any listed change
improves the hidden leaderboard. Public notebooks and cross-competition cases
provide structural analogies only. Every finalist still needs game-disjoint
matching, repeated paired evaluation, runtime validation, and a fresh score
observation.
