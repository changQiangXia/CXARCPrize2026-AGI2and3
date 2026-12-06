# ARC-AGI-3 Frontier Research Scan

Recorded:

- Date: `2026-10-25`
- UTC: `2026-10-25T04:03:05Z`
- UTC+8: `2026-10-25T12:03:05+08:00`

Scope: fresh public research relevant to ARC-AGI-3 as of the recorded date,
including recent arXiv/Zenodo papers, public repositories, official scorecards,
Kaggle discussions, and one leaderboard snapshot. This document is an evidence
and migration assessment. It does not authorize training, a remote dev run, a
kernel push, or a competition submission.

## Search method and boundaries

Sources checked:

- OpenAlex works matching `ARC-AGI-3`, sorted by publication date;
- targeted arXiv abstract and HTML pages;
- recent GitHub implementations and READMEs;
- the NVIDIA AVO technical article;
- the NVIDIA Kaggle skill's incremental discussion cache, refreshed once;
- one current Kaggle leaderboard request;
- local result and discussion DBs after refresh.

No polling loop was used. Kaggle was contacted once for the recent discussion
increment and once for the leaderboard snapshot.

Evidence grading:

- **Official:** ARC Prize/Kaggle scorecards and host discussions.
- **Code + scorecard:** public code/instructions plus an official scorecard.
- **Preprint + code/traces:** technical claim with substantial public artifacts.
- **Preprint:** paper or report without independently verified implementation.
- **Community report:** self-report or small-run Kaggle discussion.

All public-development results below are separate from the hidden competition
leaderboard. Recent models may postdate the public games, so prior model exposure
cannot be excluded.

## Current competition snapshot

One leaderboard request on the recorded date returned:

- top public score: `68.91` (Tufa Labs, submitted 2026-10-22);
- second: `68.21`;
- third: `56.02`;
- then a steep tail around `50.37`, `49.85`, and lower.

This 68.91 is a current hidden/public split leaderboard result. It must not be
confused with near-100 scores on the 25 public development games.

Recent public development results are close to saturation:

- VISTA: 25/25 games, 183/183 levels, RHAE 100 with Claude Opus 5;
- Memento 3: 25/25, RHAE 100 with Claude Opus 5;
- Tycho: 25/25, RHAE 100 with GPT-5.6 Sol and Opus 5;
- Kepler: 100 with one frozen Opus 5 configuration, server-replayed;
- OY1: 25/25 and 183/183 with GPT-6 Astra;
- Ava Zeno: 25/25 and 183/183 with a hand-crafted CPU-only agent;
- Schema / related systems also report near-100 public RHAE.

The large public-to-hidden gap is the central evaluation constraint.

## High-value findings

### 1. Lossless visual memory and active inspection

Paper: [VISTA: A Visual Harness for Reasoning in an Interactive World](https://arxiv.org/abs/2610.02200)

Code: [joshhhhhan/VISTA](https://github.com/joshhhhhan/VISTA)

Evidence: preprint + MIT code + official scorecards + three repeated runs.

GPT-5.6 Sol harness-component ladder:

| Harness configuration | RHAE |
|---|---:|
| Official textual-grid implementation | 13.33 |
| Replace text grids with PNG images | 47.32 |
| Increase action/time limits | 51.66 |
| Continuous conversation and compaction | 65.82 |
| Add GUIDE.md/WORKING.md notes | 70.05 |
| Add lossless visual memory and inspection | 94.10 |
| Add exact pixel readout | 99.00 |

Mechanism:

- every environment frame, including intermediate animation frames, is retained;
- frames are indexed by turn and frame number;
- the model receives the current final frame only;
- the model can retrieve arbitrary earlier frames;
- it can request crops at higher scale;
- it can read exact numeric pixels from selected regions;
- the current context can be compacted without deleting visual history.

Additional ablations:

- `4x` image scale was approximately as effective as `8x` while using roughly
  `75%` fewer image tokens;
- `2x` degraded performance;
- `16x` gave no clear benefit and increased cost;
- reducing context from `200K` to `100K` cost about `0.4` RHAE while roughly
  halving token usage.

Transfer to this project:

- add a per-game lossless frame/transition store;
- provide `inspect_frame`, `read_pixels`, and `history_search` operations;
- retain the final current frame in context and fetch older evidence on demand.

Risk:

- VISTA's models postdate the public games;
- public-set performance may include model-training exposure;
- exact pixel readout may be less necessary on our existing symbolic Python
  observations, but historical visual recall remains a major gap.

### 2. Programmatic memory over an append-only log

Paper: [PRO-LONG: Programmatic Memory Enables Long-Horizon Reasoning](https://arxiv.org/abs/2607.20064)

Code and logs: [alexisfox7/PRO-LONG](https://github.com/alexisfox7/PRO-LONG)

Evidence: preprint + public code/logs + multiple models and official scorecards.

Reported results:

- average `+18.0` RHAE over a matched coding-agent baseline;
- up to `97.4% best@2`;
- `4.2-5.8x` fewer billed tokens than strong specialized harnesses in the
  reported settings.

Mechanism:

- append every observation, action, and outcome to one structured log;
- do not summarize the durable history on write;
- let the agent search the log programmatically with code;
- keep only relevant retrieved evidence in the active context;
- make history readable across context compaction and fresh sessions.

Transfer:

- keep the scored model's active context compact;
- persist a complete per-game event log outside the context window;
- expose deterministic search tools over boards, frames, diffs, actions, and
  previous hypotheses;
- do not inject the whole log into prompts.

### 3. Evidence-linked memory and exact recall

Public harness: [OYLabsAI/arc-agi-3-api-harness](https://github.com/OYLabsAI/arc-agi-3-api-harness)

Evidence: Apache-2.0 code + official scorecard + public replays; one retained
25-game public run.

Reported public result:

- 25/25 games and 183/183 levels;
- score 100.0 with GPT-6 Astra;
- 6,732 environment actions;
- no per-game source or stored solution input.

Mechanism:

- exact prior frame/crop/transition retrieval;
- memory notes can cite observed transition indices;
- a supported note must reference a real transition;
- the active context can be compacted while the evidence store remains intact;
- action queues carry explicit expected observations;
- execution stops on prediction mismatch, no-op, level transition, or terminal.

Transfer:

- add evidence IDs to every memory entry;
- prohibit unsupported notes from being promoted to verified memory;
- make every level fact link to transition IDs;
- preserve raw evidence and memory provenance in run artifacts.

### 4. Prediction-checked action queues

Sources:

- OY1 public harness above;
- [Retrodict](https://github.com/ryanbbrown/Retrodict);
- [Kepler](https://github.com/Cveinnt/kepler).

Evidence: code, public scorecards, public run logs, or replay artifacts.

Common mechanism:

- a single exploratory action may be unpredicted;
- every action in a multi-action batch must carry a testable prediction;
- after each executed action, code checks predicted pixels, state, or level;
- the first mismatch stops the rest of the queue;
- no-op, level change, GAME_OVER, and WIN also stop the queue;
- the actual diff is returned as a counterexample.

Retrodict reports:

- 25/25 games and all 183 levels;
- mean RHAE `99.86`;
- 7,703 actions and approximately 660M tokens;
- uses a full log, `playbook.md`, bounded context resets, and prediction-checked
  plans.

Transfer:

- revise the earlier mandatory-prediction concept into a one-step/multi-step
  split;
- never execute a stale batch after a mismatch or state transition;
- use the mismatch diff as training/evidence data.

### 5. Active abstraction: decide when to use a world model

Paper: [Tycho: Active Abstraction with Programmatic World Models](https://arxiv.org/abs/2607.28287)

Code: [NIMI-research/Tycho](https://github.com/NIMI-research/Tycho)

Evidence: open code, official scorecards, policy comparison.

Matched public-set policy results with Claude Opus 4.8:

| Policy | RHAE |
|---|---:|
| No world model | 79.07 |
| Actor writes model itself | 85.36 |
| Actor decides when to invoke model builder | **88.49** |
| Harness repairs automatically after falsification | 83.07 |

The later selected policy reaches 100 with GPT-5.6 Sol and Claude Opus 5.

Important interpretation:

- constructing an executable model is useful but not universally beneficial;
- learning when to construct, repair, use, or bypass the model is crucial;
- transition prediction accuracy alone does not ensure the model has found the
  correct goal.

Transfer:

- keep the base agent as actor;
- expose a model-builder/verifier/planner as optional tools;
- only invoke it after a mismatch, stalled frontier, repeated failure, or when
  planning cost is justified;
- let code own verification rather than trusting prose.

### 6. Goal-first inference and a test-time digital twin

Paper: [Twin: Playing an Unknown Game with a Test-Time Digital Twin](https://arxiv.org/abs/2608.14490)

Evidence: preprint; no independent local reproduction performed in this scan.

Reported results:

- base model direct play: `7.8%`;
- standard harness: `61.1%`;
- test-time digital twin: `93.3%`;
- 179/183 public levels cleared;
- the goal was inferred before any reward on 156 of 179 solved levels.

Key claim: building a usable world model was less difficult than inferring the
correct goal.

Transfer:

- explicitly maintain competing goal hypotheses before building a full simulator;
- test object/action semantics with small discriminating probes;
- only then build transition code;
- reward-free goal inference should be a first-class component.

### 7. Ontology-error prioritization and functional roles

Paper: [OPINE-World](https://arxiv.org/abs/2607.01531)

Evidence: preprint; public public-development result reported by the authors.

Mechanism:

- provisional objects, causal explanations, and unresolved interactions are
  maintained as hypotheses;
- exploration prioritizes ontology errors, not only action uncertainty;
- abstraction, exploration, and program revision update together.

Paper: [RoleWorld: Knowledge Transfer in World Modeling with Functional Role Abstractions](https://arxiv.org/abs/2610.13172)

Evidence: preprint.

Mechanism:

- represent objects by functional roles rather than appearance-specific IDs;
- keep reusable role prototypes and environment-specific parameters;
- actively test a role hypothesis when its uncertainty affects a decision;
- update role assignments from feedback without updating LLM weights.

Possible ARC3 roles:

- player/controlled entity;
- movable object;
- obstacle;
- target;
- door/switch;
- counter/HUD;
- consumable/resource.

Transfer:

- maintain a role table with evidence and confidence;
- use role uncertainty to select probes and click candidates;
- avoid tying learned rules to raw colors or absolute coordinates;
- keep appearance-to-role assignment separate from role behavior rules.

### 8. Executable world models with exact replay

Sources:

- [Schema](https://arxiv.org/abs/2609.39140);
- [Kepler](https://github.com/Cveinnt/kepler);
- [Executable World Models for ARC-AGI-3](https://arxiv.org/abs/2605.05138).

Evidence: preprint + code/replay/trace artifacts for multiple systems.

Schema mechanism:

```text
GROUND
  -> DISCOVER
  -> VERIFY
  -> REFACTOR
  -> PLAN
  -> EXECUTE
```

The world model is an editable executable program containing:

- state grounding;
- action transition;
- renderer;
- goal/outcome test.

Kepler adds:

- historical transition replay;
- conditional prediction checks;
- first-mismatch plan cancellation;
- per-level action programs that can run without the model once certified;
- memory retained across levels but fresh per game.

An open reconstruction of Schema reports a single-run, no-fallback, sealed-agent
result of `74.05%` mean public RHAE, versus the original best-of-two `98.98%`.
This is strong evidence that run selection and retry policy materially affect
headline public numbers.

Transfer:

- start with a text rulebook;
- compile only selected rules into executable code;
- require exact replay on all observed transitions before simulator-guided
  planning;
- execute such plans one action at a time with prediction checks;
- record every model version and counterexample.

### 9. Persistent REPL and recursive context processing

Source: [Prime Agent: A Self-Improving RLM Harness](https://arxiv.org/abs/2608.23552)

Code: [PrimeIntellect-ai/prime-agent](https://github.com/PrimeIntellect-ai/prime-agent)

Evidence: open MIT harness + public ARC3 result; architecture is broader than
the ARC-specific result.

Reported ARC3 result: RHAE Best@1 from `30%` to `95.5%`.

Mechanism relevant here:

- persistent Python/IPython REPL state;
- complete histories and workspace files survive compaction;
- execution, recovery, verification, and resource accounting are separated;
- recursive programmatic access to context;
- reusable skills and subagent specifications.

Transfer:

- preserve a persistent, structured workspace rather than only a prompt;
- recover enough state after context reset;
- instrument tool health separately from score.

Subagents are not automatically beneficial and should not be added before the
single-agent memory path is validated.

### 10. Explicit frontier graph and exploration collapse

Paper: [Graph-Based Exploration for ARC-AGI-3 Interactive Reasoning Tasks](https://arxiv.org/abs/2512.24156)

Code: [arc-agi-3-just-explore](https://github.com/dolphin-in-a-coma/arc-agi-3-just-explore)

Evidence: open MIT code + third place in the earlier preview evaluation.

Mechanism:

- segment frames;
- mask probable status bars/HUD;
- hash masked states;
- maintain a directed graph of observed transitions;
- track tested actions per state;
- compute distances to states with untested frontier actions;
- prioritize visual salient click targets;
- traverse to the nearest useful frontier when the current state is exhausted.

The corrected implementation reportedly solves a median of `17` private preview
levels, one below first place in that preview setting.

Limitations:

- state-space explosion on complex levels;
- partial observability;
- nondeterminism;
- HUD detection errors;
- an original reset-edge bug caused repeated resets.

Transfer:

- use as a fallback explorer or first-action generator when the LLM stalls;
- mask HUD before hashing;
- always mark RESET action edges as tested;
- keep exploration graph evidence outside volatile context.

### 11. Hand-crafted CPU-only agent

Report: [Ava Lovelace Zeno](https://doi.org/10.5281/zenodo.23269727)

Evidence: public official scorecard + replay logs/checksums, but source code not
published.

Result:

- 25/25 public games;
- 183/183 levels;
- 7,372 actions versus 17,135 human baseline;
- 100.0;
- no LLM, neural network, trained weights, or stored solutions.

This supports deterministic frame processing, state modeling, and exploration as
a strong local baseline. It is not directly reproducible because the agent
source is withheld.

## Important negative evidence

### Public-set saturation and exploitability

Paper: [Explore Before You Solve](https://arxiv.org/abs/2605.25931)

Findings reported:

- every one of 25 public games is reachable through non-intelligent strategies;
- 10 in a single blind step;
- 5 after one probe;
- 1 via repeated ACTION1;
- 1 via diverse exploration;
- 8 via repeated simple actions with enough budget;
- a null-coordinate library vulnerability bypasses 18 games in one step.

Implication:

- public-set 100 is not evidence of hidden generalization;
- do not exploit null-coordinate behavior;
- use public games for mechanics and regression, not model selection on tiny
  score differences;
- parametric/private-like panels remain essential.

### Autonomous harness improvement does not reliably generalize

Paper: [Can LLMs Improve Their Own Harness?](https://arxiv.org/abs/2610.30499)

Evidence: controlled preprint across 27 lineages.

Findings:

- two revisions raised mean held-out RHAE by only `2.80`;
- 95% interval `[-1.44, 7.35]`;
- development gains overstated held-out gains;
- lower inference cost sometimes reduced task performance.

Implication:

- do not allow autonomous prompt/harness rewriting as the primary improvement
  loop;
- use human-designed, single-variable revisions with held-out game validation.

### Context handling matters, but evidence is still limited

Paper: [When the harness decides success](https://arxiv.org/abs/2610.26632)

Reported findings:

- truncating context is harmless when lost facts can be looked up again;
- when facts cannot be re-observed, truncation collapses success substantially;
- replacing truncation with summary compaction recovers most of a large
  Standard-to-Provider-Adapter gap in a small ARC3 study;
- retaining an explicit note-taking instruction is important;
- the study has wide uncertainty and one counted run per setting/game.

Implication:

- preserve a lossless external store;
- summarize only the active context;
- keep explicit notes as a first-class tool.

### Replay selection and tool integrity

Kepler reports:

- one source-reading agent produced an invalid perfect score and was voided;
- a supposed no-harness control reconstructed a removed harness;
- an executable planner was broken for five experimental boards while agents
  silently replaced it and scores remained high.

Implication:

- evaluate tool activation and health independently from score;
- prohibit game source access;
- keep log/trace integrity checks;
- record exact harness and tool versions.

### Current Kaggle community negative results

Discussion [750885](https://www.kaggle.com/competitions/arc-prize-2026-arc-agi-3/discussion/750885):

- same Franzen notebook produced mean `47.30` and `48.92` on two offline runs;
- per-game score difference Standard deviation was about `24.0`;
- seven games differed by more than `20` points;
- 14 active streams reduced mean to `29.90` versus `47.30`;
- stopping a level at 110k generated tokens reduced mean to `38.97` versus
  `48.11` average baseline.

Discussion [752191](https://www.kaggle.com/competitions/arc-prize-2026-arc-agi-3/discussion/752191):

- a preliminary component decomposition shows summary compaction and the
  note-taking instruction recover most of a large harness gap;
- removing the note-taking instruction loses about `27` points in that slice;
- provider reasoning replay recovers the rest, but the result depends on one
  replaced run and is uncertain.

Recent discussion titles also report repeated zero-score `COMPLETE` submissions,
model mount failures, and much slower model loading. This makes runtime
reliability an independent priority.

## Transfer assessment for this project

### P0: implement in the current Duck/Qwen harness

1. **Lossless multimodal episodic store**
   - all settled frames and animation frames;
   - exact grids, PNGs, diffs, actions, outcomes;
   - observation/transition IDs;
   - bounded persistent storage.

2. **Programmatic history search**
   - search by frame, object, action, effect, level, or transition ID;
   - fetch only relevant evidence into context;
   - no recursive log copying.

3. **Evidence-linked playbook memory**
   - supported claims require transition IDs;
   - separate working model from working memory;
   - mark checked vs assumed claims;
   - invalidate coordinates and level-specific facts on level transitions.

4. **Prediction-checked action queue**
   - single exploratory actions may omit prediction;
   - multi-action plans require a prediction per step;
   - stop on mismatch, no-op, level transition, or terminal;
   - return the observed diff to the model.

### P1: add structured scientific loop

5. **Goal-first hypothesis controller**
   - explicit 1-3 competing goals;
   - evidence references;
   - choose probes by discriminating value.

6. **Functional role table**
   - track player, movable, obstacle, target, gate, HUD, resource;
   - attach evidence/confidence;
   - test role hypotheses when outcome could alter action.

7. **Optional executable world model**
   - trigger only after repeated mismatch or prolonged stall;
   - agent-authored transition/render/goal code;
   - exact replay against all observed transitions;
   - search only inside verified model;
   - one action at a time under prediction checks.

8. **Supervisor**
   - monitor exploration collapse, repeated actions, and frontier exhaustion;
   - ask for a model, a new probe, or a goal revision;
   - do not hard-stop based only on tokens/actions.

### P2: robust fallback and later learning

9. **Graph frontier explorer fallback**
   - explicit state graph;
   - masked HUD state hash;
   - nearest untested frontier;
   - visual salience tiers for clickable components;
   - first-action insurance.

10. **Harness-learning only after a stable baseline**
    - train a small proposer on structured edit-reward pairs;
    - never let it rewrite the immutable base prompt or safety layer;
    - game-disjoint held-out validation;
    - no promotion from development-set gains alone.

## Public code worth studying

- [VISTA](https://github.com/joshhhhhan/VISTA): lossless visual memory,
  inspection, pixel readout, context-reset handoff.
- [PRO-LONG](https://github.com/alexisfox7/PRO-LONG): append-only log and
  programmatic search.
- [OY1](https://github.com/OYLabsAI/arc-agi-3-api-harness): exact recall,
  evidence-linked memory, prediction-checked batches.
- [Retrodict](https://github.com/ryanbbrown/Retrodict): log-as-context,
  playbook, plan queue, stuck-level escalation.
- [Tycho](https://github.com/NIMI-research/Tycho): active abstraction and
  free-form executable hypotheses.
- [Kepler](https://github.com/Cveinnt/kepler): executable models, replay,
  prediction checks, trace/integrity accounting.
- [Schema open reconstruction](https://github.com/brayan07/open-schema):
  controller phases, world-model/verifier/planner interfaces, RHAE replay.
- [just-explore](https://github.com/dolphin-in-a-coma/arc-agi-3-just-explore):
  HUD masking, state hash, frontier graph.
- [Prime Agent](https://github.com/PrimeIntellect-ai/prime-agent): persistent
  REPL, durable workspace, compaction and recovery.

Review these for architecture and controlled implementation. Do not copy
game-specific solutions or game-source access patterns.

## Recommended next experiment bundle

Because remote dev is expensive, implement and locally validate the first three
items before any remote run:

1. exact episodic frame/transition store plus `inspect/read_pixels/history`;
2. evidence-linked playbook persistence across context resets;
3. prediction-checked multi-action execution with first-mismatch interruption.

Keep the model, serving stack, scheduler, concurrency, and existing operator
heuristics frozen.

Local gates:

- no game-source access;
- every memory claim traces to a real transition;
- every batched action has a checkable prediction;
- a forced mismatch discards all remaining actions;
- a context reset restores the playbook and evidence pointers;
- no stale coordinate or previous-level rule is restored as verified;
- exact event/frame replay remains possible.

Remote comparison should remain a matched control/treatment pair with repeated
passes. A single run or a public-development perfect score cannot establish a
hidden-score improvement.

## Decision

Do not replace the base model or begin large-scale training based on this scan.

The strongest transferable near-term path is:

```text
lossless evidence store
  + programmatic retrieval
  + evidence-linked hypothesis memory
  + prediction-checked action queue
  + optional goal-first/world-model escalation
```

These mechanisms repeatedly appear across independent current ARC-AGI-3 systems
and are compatible with our existing Qwen/Duck architecture. They are stronger
near-term candidates than new attention modules or full-model RL.

No training, remote dev, kernel push, or submission has been started.
