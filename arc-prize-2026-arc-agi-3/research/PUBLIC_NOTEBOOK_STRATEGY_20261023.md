# ARC-AGI-3 Public Notebook Strategy

Snapshot: `2026-10-23T19:27Z`

Scope: explain why current public ARC-AGI-3 notebooks score highly, define a
selection rule, and turn their mechanisms into a controlled integration,
optimization, and cross-competition transfer plan.

Coverage of this pass:

- `56` competition discussions spanning 2026-03-29 to 2026-10-23;
- `99` deduplicated competition-scoped kernel-list records from both
  high-vote and recent-run pages;
- `19` immutable notebooks archived as exact source versions;
- `12` discussion threads recorded in the decision ledger;
- latest bounded score-refresh attempt at `19:15Z`, stopped after `429`.

The latest refresh attempt hit Kaggle `429 Too Many Requests`; earlier attempts
were also rate-limited. No blind retry was made. This report uses the same-day
archived public kernel snapshot, immutable version records, source hashes,
request logs, and discussion evidence already stored in the workspace.

Companion artifacts:

- `research/PUBLIC_HIGH_SCORE_RESEARCH_20261023.md`
- `research/PUBLIC_RECENT_RESEARCH_20261023.md`
- `research/PUBLIC_NOTEBOOK_CELL_DIFFS.json`
- `research/PUBLIC_NOTEBOOK_DISCUSSION_LEDGER.json`
- `research/PUBLIC_NOTEBOOK_SELECTION_MATRIX.csv`
- `research/FRONTIER_STRATEGY_20261023.md`
- `research/ARC3_EXPERIMENT_PLATFORM.md`

## Executive conclusion

Most high public ARC-AGI-3 notebooks are not independent algorithms. They are
copies or small forks of the same strong base:

- Duck/TAAF harness;
- Qwen3.8-Flash-Next INT4 serving stack;
- Pennyroyal/SGLang with speculative decoding;
- 10 concurrent game streams;
- context trimming and slot handover;
- Python tool loop with visual input, segmentation, persistent functions, and
  action guards.

The largest immediate explanation for a high headline is therefore:

1. a strong, expensive base stack;
2. an intact long-run execution path;
3. a favorable draw from a very noisy score distribution;
4. sometimes one real policy change such as D-prime scheduling, solved-level
   memory, or runtime hardening.

The evidence does not support selecting the notebook with the maximum number
on its page. It supports selecting an exact, versioned control first and then
extracting one mechanism at a time.

## 1. Why the high-score notebooks score highly

### 1.1 The shared base does most of the work

The Franzen-family base already contains the expensive parts that are hard to
reproduce:

- a model capable of multi-step tool use;
- image and ASCII board representations;
- segmentation and object tracking;
- persistent Python functions;
- context trimming and episode continuation;
- dynamic scheduling across many games;
- failed-action, no-op, stale-state, and terminal-action guards.

The public high-score scan found the harness patch body byte-identical across
the leading archived notebooks:

`07fd859e7ce7ad8ac8a2f8f726d862660c1be1abc97560a63b5985703ddf7f4f`

Several apparently different notebooks are therefore mostly packaging:

| Notebook | Best public | Source-level finding |
|---|---:|---|
| `dfranzen` v1 | 34.30 | The base execution engine |
| `jingshuifu` v1 | 33.22 | Base code; demo configuration differs |
| `heliosli` v1 | 32.60 | Executable code equivalent to the base |
| `leoprovorov` v1 | 31.73 | Executable code equivalent to the base |
| `bang1850` v4 | 29.08 | Mostly base packaging with launcher/demo changes |

This is not evidence that the titles are fraudulent. It is evidence that the
score is primarily an observation about the shared base and runtime, not a
controlled comparison of unique algorithms.

### 1.1.1 Code-cell audit

The archived notebooks were compared cell-by-cell against `dfranzen` v1 using
executable-source hashes:

| Notebook | Code cells | Added/replaced cells vs base | Main added categories |
|---|---:|---:|---|
| `dfranzen` v1 | 11 | 0 | exact base |
| `heliosli` v1 | 11 | 0 | exact executable source |
| `leoprovorov` v1 | 11 | 0 | exact executable source |
| `dfranzen` v3 | 11 | 1 | config |
| `jingshuifu` v1 | 11 | 1 | demo/runtime config |
| `tantan0327` v1 | 12 | 1 | D-prime priority cell |
| `weitaoguo/form-d1` v1 | 13 | 3 | D-prime + config/reporting |
| `lalalia9` v1 | 11 | 2 | solved-level memory + bootstrap |
| Sujan v9 | 11 | 4 | memory, watchdog, level-1 floor, launcher |
| `yukailiu` v25 | 13 | 7 | D-prime, serving config, runtime changes |
| `prvsiyan` v17 | 17 | 10 | input hashes/fallbacks, launch/watchdog, timing |
| `lordhansolo` v293 | 9 | 9 | distinct 14-stream vLLM/trim/scheduler architecture |
| `sirikilohit` v1 | 27 | 26 | distinct 16-stream UCB/memory/context stack |

`dfranzen` v1, `heliosli` v1, and `leoprovorov` v1 have the same full
executable-source hash:

`34d2bd99f98fc759840cfb4cc66ebe9a342a305b9f90f57d32fc70fe2f9bd9da`

Their best public observations differ by `2.57` points. This is direct evidence
that packaging identity and run variance can dominate a headline comparison.

The detailed JSON retains added-cell hashes, category tags, and representative
lines without copying entire notebooks.

The winner branches also show that experiment count and architecture depth are
not monotonic with best public score:

- `lordhansolo` accumulated 306 versions; v293 reached `23.84`, while many
  intermediate versions had no score or error.
- `sirikilohit` v1 reached `22.53` with a much larger serving/context/memory
  rewrite; v5 later reached only `17.54`.

Both are valuable mechanism/serving donors, but neither should displace the
exact control solely because its notebook is newer or more elaborate.

Newly frozen best-source hashes:

| Kernel/version | Score | Source SHA-256 |
|---|---:|---|
| `lordhansolo/...@v293` | 23.84 | `c8f1b9d615a2bba8565af8de035a7467fd16efd44eaaee406d2468d5e13c5a63` |
| `sirikilohit/...@v1` | 22.53 | `66067ef32da4fa4ca9f593e624ed6efcb42e0e8ac845582bc914cd0493bb3cab` |
| `mayankraaz/...neural-bfs-episodic-solver@v8` | 29.25 | `b22751e83ef052a463db855f64119cabc72ace046fc2c2c3d2a4515c692c4d15` |
| `nihilisticneuralnet/...persistent-memory-bfs-arc-solver@v3` | 0.46% | `3a5038de4390334fa3083851c649b086160a1b1ad9e1d4ac650a3bbd21c54fe8` |

### 1.2 Public score variance is larger than most claimed improvements

Immutable-version histories show large spread:

| Family | Scores used | Mean | Median | Population SD | Max |
|---|---|---:|---:|---:|---:|
| `dfranzen` | 34.30, 27.27, 33.68 | 31.75 | 33.68 | 3.18 | 34.30 |
| `heliosli` | 32.60, 23.39, 26.29, 27.72, 29.88, 26.81, 26.61, 0.00 | 24.16 | 26.71 | 9.48 | 32.60 |
| `sujan` | 31.93, 27.24, 26.92, 20.65 | 26.69 | 27.08 | 4.01 | 31.93 |
| `lalalia9` | 31.46, 26.70 | 29.08 | 29.08 | 2.38 | 31.46 |
| `yukailiu` | 28.91, 30.80, 21.88, 20.86, 25.78, 30.22, 28.40 | 26.69 | 28.40 | 3.69 | 30.80 |
| `bang1850` | 29.08, 19.22, 21.90, 3.13, 22.13, 24.61, 8.06, 19.15 | 18.41 | 20.56 | 8.06 | 29.08 |

The same Franzen-family code has also been reported with mean `25.77`, SD
`3.93`, median `26.19`; another immutable replay moved from `27.80` to `21.01`.

Consequence: a `+1` or `+2` headline difference from one run is not enough to
promote a mechanism. A useful decision needs repeated passes on a fixed game
panel and paired game-level comparison.

### 1.3 D-prime is a real mechanism, but the public evidence does not isolate it

Our candidate, `dennis6886` v2, and `yukailiu` v25 share the same D-prime
priority-cell hash:

`7e04e8042a9a47688e07deb8785299e4690b6a0641b47da6fee531b017665e76`

Observed scores for that family include:

- `32.59` (`dennis6886` v2);
- `30.80` (`yukailiu` v25);
- `25.78` (our v9).

The correct conclusion is:

- deterministic code failure is unlikely;
- a stable D-prime gain is also unproven;
- hidden-game starvation remains a plausible mechanism because fresh-first
  queueing was removed;
- hidden per-game start/action-allocation telemetry is still the missing
  discriminating evidence.

### 1.4 Some modules are worth importing, but their score effect is unproven

| Mechanism | Best public evidence | What is credible | What is not proven |
|---|---|---|---|
| Solved-level memory | `lalalia9` v1 `31.46`; identical-code v2 `26.70` | Clean single-mechanism implementation | Stable score gain |
| D-prime scheduler | `32.59-33.55` in several forks | Real scheduler change, plausible family | Causal gain from one run |
| Memory + watchdog + level-1 floor | Sujan v9 `31.93` | Concrete interventions | Attribution among three changes |
| Input hashes/fallbacks/watchdog | `prvsiyan` v17 `30.65` | Lower zero-score/reproducibility risk | Direct RHAE gain |
| Persistent tools/animation schema | `yukailiu` later versions | Better tool reliability | Relation to v25 score |

### 1.5 Five-level explanation of a public score

Use this order when asked “why did this notebook score high?”

1. **Execution level:** did all games start, act, produce artifacts, and finish?
2. **Base level:** is it the known strong model/harness/serving stack?
3. **Distribution level:** where does the run sit in the full version history?
4. **Diff level:** which executable cells differ from the nearest parent?
5. **Causal level:** did a paired control show the same direction?

A notebook that fails levels 1-4 should not be used as an algorithmic donor.

### 1.6 Discussion and runtime evidence

The discussion snapshot adds five important constraints:

1. **Metric display units are not comparable across eras.** The early
   `0.46`/`0.54` BFS/FORGE titles mean `0.46%`/`0.54%`, not `46%`/`54%`
   ([discussion 685805](https://www.kaggle.com/competitions/arc-prize-2026-arc-agi-3/discussion/685805)).
   They must not be ranked against current `34.xx` observations without an
   explicit unit/metric conversion.
2. **The Franzen-copy control distribution is known.** Hundreds of copies
   produced mean `25.77`, SD `3.93`, median `26.19`. A single draw needs about
   `+8` points for roughly 90% one-sided confidence; if the baseline mean is
   known, four draws reduce the one-sided threshold to about `+2.5`
   ([discussion 745062](https://www.kaggle.com/competitions/arc-prize-2026-arc-agi-3/discussion/745062)).
3. **Public-game rank is not a reliable LB proxy.** One participant reported a
   Pearson correlation of `-0.32` between public-game ranking and LB across five
   versions, although the sample is too small to estimate a stable correlation.
4. **Offering a new observation view is not enough.** A lexicon view was read
   in `0/1130` calls without a prompt cue, then in about `12%` of calls after
   cueing, but a matched 10-game/25-minute run showed `42 vs 40` levels and no
   visible score effect
   ([discussion 746295](https://www.kaggle.com/competitions/arc-prize-2026-arc-agi-3/discussion/746295)).
   Tool adoption rate must be measured before attributing score effects.
5. **Runtime reliability remains a major zero-score source.** Kaggle's analysis
   of 500 errors found roughly one third were untraceable hangs and almost 20%
   omitted GPU enablement
   ([discussion 727119](https://www.kaggle.com/competitions/arc-prize-2026-arc-agi-3/discussion/727119)).

Recent reports also show high LB values around `45` and large reshuffles after
shared solutions. Those values have no archived exact source/version in the
current donor set, so they are treated as “inaccessible high observations,” not
as mechanisms we can copy.

### 1.7 Three Milestone-2 winners are same-family but not identical

The public comparison shows all three winning solutions use Duck/TAAF and
Qwen3.8-Flash-Next, but they differ materially in serving and context policy:

| Dimension | `dfranzen` | `lordhansolo` | `sirikilohit` |
|---|---|---|---|
| Server | SGLang Pennyroyal | vLLM nightly | SGLang Pennyroyal |
| Active games | 10 | 14 | 16 |
| Context | ~118k -> 59k | ~126k -> ~82k | ~57k -> 45k |
| Allocation | trim-based priority | 3,900s/game cap | shared pool + UCB slices |
| Memory policy | level transfer/priority | prompt/tool rewrite | solved-level memory + context watermarks |
| Public score at comparison | 27.89 | 23.84 | 22.53 |

Source:
[discussion 744792](https://www.kaggle.com/competitions/arc-prize-2026-arc-agi-3/discussion/744792).

The lesson is not “copy the notebook with the most streams.” It is that active
games, trim thresholds, turn caps, token accounting, priority policy, memory,
and server choice form a coupled scheduling system. Optimize it with paired
telemetry, not by mixing constants from different serving stacks.

Tufa’s original write-up also reports that the main gains came from better base
models and multimodality, while hand-crafted task-specific tools sometimes
hindered the model’s creative behavior
([discussion 717133](https://www.kaggle.com/competitions/arc-prize-2026-arc-agi-3/discussion/717133)).
This is a direct warning that prediction gating, lexicon views, and layered
memory are not automatically useful. Each must demonstrate adoption and score
gain.

### 1.8 Early BFS/FORGE branch: quarantine, do not copy blindly

One early FORGE fork reached `0.46%` with persistent action-effect memory and a
BFS solver. Its seven scored versions ranged from `0.08%` to `0.46%`
(mean `0.203%`, SD `0.127%`). Another FORGE kernel had 60 versions, with the
best `0.54%`, repeated `0.00%` results, and many unscored/error versions.

The archived source instantiates game classes directly for BFS. This is a
critical rules boundary:

- searching over the **observed agent environment** can be legitimate;
- loading hidden game source/classes or bypassing the counted action interface
  is not a technique we should adopt;
- these early scores use different metric-era units and are not comparable with
  current `34.xx` observations.

Use the branch only as a source of generic ideas: action-effect memory,
state-hash deduplication, and search over legally observed transitions.
Quarantine the direct-engine implementation until rules and hidden-run access
are explicitly verified.

### 1.9 Votes and educational value are not score evidence

High-vote mechanism demonstrators from an earlier score era include:

| Notebook | Votes | Scored versions | Best | Mean |
|---|---:|---:|---:|---:|
| `wuliao0/duck-qwen3-8-anim-base` | 292 | 13 | 4.33 | 3.19 |
| `chiakazirim/duck-qwen3-8-tuned` | 219 | 1 | 4.50 | 4.50 |
| `scottlegrand/taaf-flashnext-sheetu12b-0922` | 196 | 1 | 6.09 | 6.09 |

These notebooks are valuable for studying animation schema, tuning and serving,
but their page votes do not make them current high-score baselines. Model and
scoring eras must be matched before comparing values.

The original Tufa write-up used 4x board images for Qwen3.6. The later Franzen
M2 stack uses 10x. Therefore the visual-upscale experiment must compare 4x and
10x on the same current model; neither historical setting is automatically
correct.

### 1.10 Titles can be stale or unrelated to executable code

Recent examples:

| Notebook | Title claim | Immutable version evidence | Executable mechanism |
|---|---|---|---|
| `mayankraaz/...neural-bfs-episodic-solver` v1 | “LB 46.2%” | v1 unscored; v8 best `29.25`; v9 `26.91` | Franzen + D-prime + solved-level memory + startup keepalive; no independent neural BFS implementation |
| `rajrajak99/...apex-sota-lb-31-54` | “SOTA LB 31.54” | v2 `27.80`; v3 `0.00` | No evidence of a 31.54 score |
| `defiaudit/agi3-duck-qwen38-anim-v2` | animation v2 | best `2.58`; multiple errors and sub-3 scores | Animation schema experiment, not a current high-score method |

The mayank kernel’s seven scored versions range from `0.20` to `29.25`
(mean `19.72`, SD `11.82`). Its major useful contribution is startup keepalive,
not the title’s claimed BFS architecture.

Selection rule: never admit a mechanism from a title. Require exact version
score, source hash, executable mechanism, and preferably a matching write-up.

## 2. How to select public notebooks

### 2.1 Hard vetoes

Reject a notebook from the core baseline pool if any condition holds:

- competition-filtered search returns an unrelated notebook that does not
  consume ARC3 inputs or produce an ARC3 submission;
- best score is reported only for an unversioned “latest” source;
- no immutable version/source hash can be recovered;
- executable identity cannot be separated from packaging;
- it depends on hidden game source, private state, or prohibited data;
- it creates a placeholder submission rather than a complete artifact;
- the required model/runtime does not fit available hardware;
- it has no fail-closed submission/schema path;
- a single run is the only evidence and no local evaluator can test the
  mechanism.

### 2.2 Selection scorecard

Score each candidate out of 100:

| Dimension | Weight | Evidence required |
|---|---:|---|
| Source identity | 20 | Exact version, source hash, metadata, parent lineage |
| Score distribution | 20 | Full version history: mean/median/SD/max/failure rate |
| Mechanism isolation | 15 | Executable diff to nearest parent; one attributable variable |
| Local controllability | 15 | Env switch, deterministic tests, offline replay or simulator |
| Runtime fit | 10 | Model size, VRAM/RAM, source dependencies, timing |
| Observability | 10 | Per-game actions, tokens, levels, starts, trims, artifacts |
| Compliance/integration cost | 10 | Rules, license, no leakage, manageable merge surface |

Interpretation:

- `85-100`: exact control or core component;
- `70-84`: mechanism donor for a controlled experiment;
- `55-69`: implementation/reference only;
- `<55`: diagnostic evidence, not a baseline candidate.

### 2.3 Recommended tiering

**Core controls**

- `dfranzen` v1: exact base control.
- `dennis6886` v2: exact recent D-prime control.

**Mechanism donors**

- `lalalia9` v1: solved-level memory.
- `prvsiyan` v17: input hashing, mount fallbacks, timing, watchdog.
- Sujan v9: extract the level-1 priority floor and watchdog separately.

**Reference only**

- `tantan0327`, `weitaoguo`, `shiiin9`: scheduler formula/source comparison.
- `yukailiu` v25: runtime lineage and persistent-tool evolution.

**Packaging/noise evidence**

- `heliosli`, `leoprovorov`, `jingshuifu`, `bang1850`.

These are useful for proving score variance and source duplication, not for
claiming a new algorithm.

The full matrix is in
`research/PUBLIC_NOTEBOOK_SELECTION_MATRIX.csv`.

### 2.4 Selection procedure

1. Archive the best-scored version and the latest version separately.
2. Compute executable-cell/patched-file hashes against the nearest parent.
3. Build the dependency graph from metadata and code references.
4. List every mechanism and classify it as model, serving, scheduler, context,
   memory, visual, action, guard, or packaging.
5. Compute the full version-score distribution.
6. Run the hard vetoes.
7. Score candidates with the rubric.
8. Promote only the exact controls and one-variable mechanism donors.

## 3. How to integrate public solutions

### 3.1 Do not merge whole notebooks

Merging whole notebooks mixes code identity, runtime dependencies, prompts,
guards, and stochastic policies. The resulting score cannot be attributed.

Use **mechanism donation**:

```text
exact base runtime
  + one donor mechanism behind an explicit switch
  + telemetry and fail-closed artifacts
  + paired local/replay test
  + only then another mechanism
```

### 3.2 Stable integration interfaces

Keep these surfaces independently versioned:

| Surface | Examples |
|---|---|
| Model/serving | weights, tokenizer, token map, SGLang parameters |
| Scheduler | FIFO, Franzen priority, D-prime, level-1 floor |
| Context/memory | trim policy, solved-level memory, layered hypotheses |
| Visual policy | upscale, history images, animation inspection |
| Action policy | batch size, no-op/death guards, prediction gate |
| Runtime safety | input hashes, mount fallback, watchdog, artifact checks |
| Telemetry | per-game starts, actions, tokens, trims, first action, completion |

Every experimental mechanism should have:

- `off` and `on` behavior;
- a status artifact showing whether installation succeeded;
- a fail policy: fail-open only for optional enrichment, fail-closed when the
  submission path or deterministic contract would become invalid;
- deterministic unit tests;
- a paired promotion and kill rule.

### 3.3 Integration order

1. **Runtime correctness:** exact model, mounts, server, artifact generation.
2. **Telemetry:** per-game allocation and action/token accounting.
3. **Cheap deterministic policies:** image upscale, tool-output budget.
4. **Context/memory:** solved-level memory or layered memory.
5. **Action policy:** prediction-gated stepping.
6. **Scheduler:** priority floor, then watchdog/decay.
7. **Fine-tuning:** imitation from successful trajectories, if rules and
   licensing allow.

Do not combine two scored policy changes before one has paired evidence.

### 3.4 Ensemble interpretation

Classic prediction ensembles do not directly transfer to sequential games:

- agents produce different trajectories;
- actions cannot be averaged;
- combining policies can change the environment state;
- running several full agents multiplies serving cost.

Useful analogues are:

- **candidate portfolio:** retain exact base and one mechanism finalist, then
  select only at the end with fixed rules;
- **policy routing:** choose scheduler/agent by observable game/level state,
  only if routing itself is validated;
- **trajectory reranking:** possible only with counterfactual replay or a
  verified simulator, not on hidden games;
- **heterogeneous candidate pool:** create diversity before selection, but do
  not claim an average of non-comparable RHAE runs.

## 4. How to optimize ARC-AGI-3

### 4.1 Optimize the actual metric

RHAE is completion-first. Public trajectory evidence indicates:

- reducing actions by 10% was worth roughly `+0.81`;
- completing one extra level per game was worth roughly `+7.88`.

Therefore the priority is:

1. prevent zero-action and starved games;
2. complete more levels;
3. correct early goal hypotheses;
4. reduce action/token waste;
5. only then polish action efficiency.

### 4.2 Required local measurements

- mean/median RHAE;
- completed levels and full-game wins;
- actions per level;
- prompt/completion tokens per action;
- image-token share;
- context trims and handovers;
- first-action latency;
- timeout/censoring;
- per-game paired delta;
- game-cluster bootstrap CI;
- failures classified as early-goal error, loop, hidden state, HUD confusion,
  runtime failure, or truncation.

### 4.3 Promotion ladder

| Stage | Evidence | Promotion |
|---|---|---|
| Local unit/schema | Deterministic tests | May run dev |
| Integration dev | Real model, artifacts, first actions | May enter panel |
| 4-pass stable screen | Directional paired gain | May enter full panel |
| 8-pass public panel | MDE and hard-tail gate | May become finalist |
| Parametric transfer | Same direction | Reduces hidden-set risk |
| Final portfolio | Base hedge + finalist | Submission decision |

## 5. Which tricks can be transferred

| Trick | Cross-competition evidence | ARC3 mapping | Required test | Main risk |
|---|---|---|---|---|
| Rule/scoring baseline first | Kore 1st rules beat early RL; Maze 1st single scoring function | Deterministic HUD/no-op/action scorer and safety fallback | Compare with exact base replay | Rule overfit |
| Hidden-parameter estimation | Lux 4/4 top teams estimated unobserved parameters | Goal/mechanic hypotheses plus explicit `verified/assumed/refuted` state | Better prediction and completion | Stale assumptions |
| Imitation from expert replays | Lux 3rd/4th/9th used top replay data | Fine-tune a dense pilot from successful ARC3 trajectories | Game-disjoint holdout and paired panel | Leakage/licensing |
| Agent schema/budget | Autonomous Agent: failures concentrated in tool/schema/budget | Strict tool contract, compact outputs, explicit token/time budgets | Integration dev and zero-action rate | Fewer exploration calls |
| Action-cost model | AI Security measured decode/hops; 79-89% wall-clock decode | Track prefill/decode/tool-hop costs; test upscale 4 | Tokens/action and actions/game | Visual misread |
| Prediction gate | Coding-agent harness reports graded predictions and batch stop | Require one code-gradable consequence per paid action | Coverage and paired RHAE | Model ignores format |
| Large candidates/voting | Math agent used generated candidates plus reward voting | Only if multiple rollout trajectories/action plans are available | Cost-adjusted counterfactual score | No game replay |
| Heterogeneous ensemble | Multiple model families add diversity in tabular contests | Portfolio of agent policies, not action averaging | OOF-equivalent panel and correlation | Compute/runtime |
| Submission hedging | Final portfolios protect against shakeup | Keep exact base plus one robust mechanism finalist | Hidden-risk and artifact audit | Limited final slots |
| Fail-closed instrumentation | Reliability-heavy public kernels | Input hashes, mount fallback, server watchdog, self-tests | Fault injection | No direct score gain |
| Public-intel differential | Selected past competitions | Extract executable diff, not title/votes | Hash + paired test | Mistaking copies for gains |

### 5.1 Optimal replay trap

A newly released public dataset contains all 25 public games solved in 5,502
actions, including six proven shortest paths
([discussion 752014](https://www.kaggle.com/competitions/arc-prize-2026-arc-agi-3/discussion/752014)).

It is valuable for:

- harness and parser stress tests;
- animation/state-transition replay;
- reverse rule mining;
- checking search/path-efficiency lower bounds.

It is not sufficient for naive SFT:

- optimal routes contain no probes, hypothesis failures, or recovery behavior;
- they contain coordinates that may not encode the underlying rule;
- a hidden game quickly leaves the demonstration distribution after one
  suboptimal action;
- the target model may not support backpropagation on the available GPU.

If fine-tuning is attempted, use exploration-rich successful trajectories with
probe/failure/recovery transitions, game-disjoint validation, and a paired
inference-harness comparison. The earlier self-reported LoRA result of `+2`
public-game points is a cheap pilot signal, not a hidden-score promise.

## 6. Cross-competition evidence and limits

### Lux AI Season 3

Transferable:

- hidden parameter estimation is a first-class module;
- imitation from public expert replays is a fast route to a strong baseline;
- map symmetry is a strong invariant and augmentation;
- policy switching after parameter confidence rises;
- opponent diversity matters for self-play.

ARC3 mapping:

- estimate the current goal and hidden mechanics;
- separate verified facts, hypotheses, and plans;
- fine-tune a dense pilot on game-disjoint successful trajectories;
- do not train from random initialization.

Limits: Lux has a fast simulator and repeated matches; ARC3 scoring runs are
expensive and cannot be used as a self-play arena.

### Maze Crawler

Transferable:

- define the true win condition first;
- one interpretable scoring function can outperform a complicated model in a
  constrained environment;
- hold out mirror/similar games to test robustness.

ARC3 mapping:

- code-detect level completion, HUD-only changes, and action validity;
- use deterministic action scoring as an executive;
- test anti-stagnation and routing rules on similar public games.

### Kore 2022 Beta

Transferable:

- rule-based minimum-force and resource accounting beat early RL;
- first read the official starter and exact mechanics;
- optimize the layer where uncertainty is low.

ARC3 mapping:

- choose actions with deterministic search when the transition model is known;
- reserve LLM reasoning for hypothesis creation, not arithmetic and path
  finding.

### Autonomous Agent Prediction Beta

Transferable:

- most catastrophic failures are tool/schema/time-budget failures;
- validate the final configuration artifact locally;
- use a fixed budget-aware workflow.

ARC3 mapping:

- keep private/offline metadata valid;
- startup self-tests before model work;
- cap context, tool output, and action batches;
- require retrievable status artifacts.

### AI Agent Security

Transferable:

- measure wall-clock as decode, prefill, and tool hops;
- use non-score completion/runtime signals for diagnosis;
- validate the cost model on the actual platform.

ARC3 mapping:

- the existing serving profile shows model calls dominate action wall-clock;
- image tokens are 13.47% of prompt at 10x;
- test upscale 4 and compact visual evidence.

### AI Mathematical Olympiad Prize

Transferable:

- the winning family turned a coding model into a tool-integrated reasoning
  agent with Python feedback;
- the second-place family trained a separate reward model and used it for
  weighted majority voting over generated solutions.

ARC3 mapping:

- the Python REPL and deterministic search are already the right executive;
- a verifier/score model could rank candidate action plans only when a legal
  local simulator or observed transition model can evaluate outcomes;
- do not “vote” across full trajectories after the fact without counterfactual
  replay.

The direct lesson is to separate **proposal** from **verification**, not to add
another free-form reasoning prompt.

### Classic heterogeneous ensembles

Transferable:

- diversity and honest out-of-fold selection matter;
- weights are selected on validation, never LB.

ARC3 mapping:

- build policy diversity first;
- evaluate per game with paired resampling;
- select a portfolio, not an average of trajectories.

## 6.5. Late source and generator audit

Two late audits changed the experiment ordering without creating a new
leaderboard claim.

### Exact Franzen patch identity

`prvsiyan/arc-agi-3-stock-taaf-action7-shadow` v17 scored `30.65`. Its 499 KB
harness patch is byte-identical to Franzen v1 and to our current candidates:
`07fd859e7ce7ad8ac8a2f8f726d862660c1be1abc97560a63b5985703ddf7f4f`.
The 73-file MIT TAAF source bundle also matches every pinned size and hash.

The same patch appears in all 15 archived notebook versions. Their 14 selected
numeric scores range from `29.08` to `34.30`, with mean `31.961` and population
SD `1.530`. This is a selected-best sample, not a repeated-run estimator, but it
settles the base identity: our candidate is already built on the same
executable patch and scheduler/analyzer settings.

The separate repeated-submission estimate is mean `25.77`, SD `3.93`. The
selected-best and repeated-run distributions answer different questions; our
`25.78` result is close to the latter and therefore does not contradict the
exact patch identity.

Franzen's v1/v3 pair is another behaviorally matched sample: ten of eleven code
cells are identical and the only changed cell affects interactive demo setup,
which the true-submission branch overrides. Their scores are `34.30` and
`33.68`.

Consequences:

- Action7/undo exposure, priority scheduling, animation, diff images,
  frame-diff hints, stale-state guards, batch no-op guards, and persistent
  functions are already baseline capabilities;
- do not describe them as missing improvements;
- `25.78` should be investigated as a run/memory/integration outcome against
  this exact base, not as evidence of an unknown or inferior notebook lineage;
- v16 and v17 of `prvsiyan` were nominally the same recipe, with v17 adding
  input/export/watchdog reliability, yet their scores were `27.83` and `30.65`.
  This reinforces completion/variance control before further prompt surgery.

Details are in `research/PRVSIYAN_ACTION7_SHADOW_AUDIT_20261024.md`.

### Lordhansolo source dataset

The v293 `lordhansolo` wrapper is only 16 KB, but its attached TAAF source
dataset carries the real executable lineage. The notebook timestamp and pinned
data-source ID resolve the exact input to dataset version 297, commit
`d660724`: 14 concurrent jobs and a 3,900-second per-game cap. It preserves
model serving, prompt/tool code, history compaction, and runtime hardening.

The strongest actionable findings are:

- it uses `MULTIMODAL_UPSCALE=4` and caps image preprocessing at 65,536
  pixels, independently strengthening our pending upscale-4 experiment;
- exact v297 asks for a clear probe or plan and a comparison against the
  observation; the later v305 adds the explicit “no full certainty” wording;
- its sandbox supports persistent Python modules whose saves require concrete,
  non-tautological regression checks;
- context compaction preserves action plans and saved-module catalogs while
  targeting 81,536 request tokens;
- the runtime adds bounded vLLM restart, prefix-cache validation, MTP, FP8 KV,
  and explicit memory telemetry.

The exact v297 snapshot is preserved separately from the later v305 head, so
post-score changes are no longer conflated with the 23.84 run. It scores below
our existing 25.78 observation. Its mature version table shows a
roughly 22-24 recent plateau (`v291=22.24`, `v293=23.84`, `v298=22.16`), not
evidence of a 34+ replacement. Details are in
`research/LORDHANSOLO_TAAF_SOURCE_AUDIT_20261024.md`.

### Sujan v9 mechanism split

The `31.93` Sujan notebook bundles several changes. Code-level review rejects
two of its advertised upgrades as written:

- its “episodic memory” reads title-case keys from `_summarized_knowledge`,
  while the base patch uses snake-case keys and suppresses all memory updates
  under `ARC3_MEMORY_SECTIONS=off`; it therefore falls back to a constant;
- its “watchdog” increments on prompt construction, not environment actions,
  so inspection turns can trigger it.

The level-1 priority floor (`level=1`, `actions<75`, `max(value,250)`) remains a
clean later experiment. The same version also changes guards, so its headline
score attributes to no single mechanism. Details are in
`research/SUJAN_V9_MECHANISM_AUDIT_20261024.md`.

The final bounded attempt to enumerate current top kernel scores was made at
`2026-10-23T19:15:00Z`. Kaggle returned HTTP `429 Too Many Requests` from
`ListEntities` and produced a zero-byte output. No retry was made. High display
values above the archived exact-version maximum therefore remain **unmatched
observations**, not mechanism evidence.

The mandatory prediction gate remains pre-registered but should not be promoted
as the default next candidate. The public branch gets value from prediction
discipline without rejecting every action that lacks a machine-graded
prediction. A soft prediction ledger plus mismatch-only batch truncation is the
lower-risk follow-up.

### Skyfall generated games

The 11-game generator shelf provides 85 levels and has now been converted into
an offline Arcade-compatible panel. Runtime verification is strong: all 2,266
canonical actions replay frame-for-frame, all 11 games reach `WIN`, all 55
manifest seed instances start deterministically, and the official offline
Arcade smoke completes on every game.

The corpus is nevertheless winning-only: all action rows are valid, no failed
line is packaged, and all four exploration/world-model label columns are empty.
It is suitable for independent OOD and tool/parser regression testing, not
direct exploration SFT. Its 11 specs cover 30/46 official vocabulary terms
(65.2%), omit high-prevalence static hazards, topology wrap, plate gates,
swapping/terraforming, and program composition, and make all refusal feedback
visible. It therefore complements rather than replaces the official and
parametric panels. Details are in
`research/SKYFALL_GENERATOR_AUDIT_20261024.md`.

## 7. Applied experiment plan

### P0: Freeze controls

- exact Franzen base;
- exact D-prime control;
- model/tokenizer/token-map/dataset hashes;
- serving and input configuration.

### P1: Complete current memory experiment

The memory-only submission ref `57567132` is `COMPLETE` at `30.23`, public rank
`650/4770` (top 13.63%). This is `+4.45` over the prior D-prime run and above
the three-run memory-family mean, but the change removed D-prime and added
memory together. Freeze it as the current best base; do not claim memory alone
caused the gain.

### P2: Visual upscale 4

Local candidate:
`kaggle_kernels/candidate_duck_memory_up4/`

Control `10x`, treatment `4x`, all else frozen. Gate on completion first,
image-token reduction second, wall-clock/tokens third.

This is the lower-risk next mechanism: it adds no model-format compliance
surface and current token accounting provides a direct diagnostic.

The late `lordhansolo` source independently uses upscale 4 and a 65,536-pixel
image cap. Treat this as design corroboration, not a score result.

Do not increase the Franzen base's 10 active streams as part of this branch.
The `lalalia9` paper-track summary reports that 12 streams looked neutral on
public simulations but lost roughly 7-8 hidden points.

### P3: Prediction-gated action

Local candidate:
`kaggle_kernels/candidate_duck_memory_predgate/`

- every paid action needs a code-graded prediction;
- malformed prediction costs zero actions;
- first mismatch stops the batch;
- startup canaries and persistent coverage metrics are installed.

Gate: coverage `>=99%`; at least `+1.0` mean RHAE or `+2` completed levels;
tokens/action increase no more than 15% unless completion improves.

This has higher mechanism upside but also higher adoption risk: Tufa found that
extra handcrafted tools can hinder the model, and the lexicon study showed an
offered view can remain unused. Run after the cheap visual-token experiment
unless the memory submission reveals an action-control bottleneck.

The exact `lordhansolo` v297 source asks for a clear probe or plan rather than
a machine-graded prediction on every action; later v305 makes the softer
policy explicit. Retain the hard gate as an ablation; test a soft prediction
ledger and mismatch-only batch truncation before making it a release candidate.

### P4: Level-1 priority floor

This is the only Sujan v9 mechanism that survives code-level review cleanly.
Test only after P2/P3. Use `max(priority, 250)` for fresh level-1 games up to
75 actions. Measure fresh-game start rate and whether progressing games are
starved.

### P5: Watchdog

Test last. Count trigger rate, post-trigger actions, RESET rate, completed
levels, and false triggers. The prior one-game gains were not reproducible.

### P6: Imitation fine-tuning pilot

- existing checkpoint only;
- game-disjoint holdout;
- successful trajectories plus probe/failure/recovery segments;
- do not train only on shortest-path oracle routes;
- assistant-token loss;
- compare against the same inference harness;
- evaluate token/action and latency, not just training loss.

### P6.5: Tested persistent modules

The exact Franzen patch already has game-scoped persistent functions. Do not
re-add persistence. After the visual-token experiment, test only the newer
source's incremental layer around `save_module`, `load_module`, and
`read_module`:

- saves are atomic;
- each save includes tests over frozen observations;
- tautological tests are rejected;
- contradicted rules gain observed counterexamples;
- saved modules survive context compaction and level transitions.

This is a better use of local compute than generating another winning-only
trajectory corpus.

## 8. Final decision rule

Do not ask “which notebook has the highest number?”

Ask:

1. Is it the exact scored version?
2. What is its full score distribution?
3. Which executable mechanism actually differs?
4. Can that mechanism be isolated locally?
5. Does a paired panel show completion-first gain?
6. Does it preserve fresh-game coverage and runtime reliability?
7. Does it survive a game-disjoint transfer panel?

Only mechanisms that pass all seven questions should enter the final
submission portfolio.

## Evidence grading

- **High:** official rules, immutable source hashes, archived version scores,
  complete local test results.
- **Medium-high:** multiple public runs with the same executable mechanism.
- **Medium:** a single public run plus mechanism-consistent telemetry.
- **Low:** notebook title, vote count, best-version display, or one headline
  score without code identity.

The public evidence is sufficient to identify valuable mechanisms. It is not
sufficient to declare a hidden-set score gain without paired evaluation.

## Primary links

Public ARC-AGI-3 sources:

- [Daniel Franzen base](https://www.kaggle.com/code/dfranzen/arc-agi-3-milestone-2-solution)
- [D-prime source](https://www.kaggle.com/code/shiiin9/affectify-arc-31-54-in-a-single-sub)
- [Solved-level memory source](https://www.kaggle.com/code/lalalia9/arc3-franzen-v19)
- [Sujan combined candidate](https://www.kaggle.com/code/sujanmajhisuzan/arc-agi-3-m2-top-submission)
- [Runtime-hardening candidate](https://www.kaggle.com/code/prvsiyan/arc-agi-3-stock-taaf-action7-shadow)
- [Lordhansolo source-linked notebook](https://www.kaggle.com/code/lordhansolo/built-on-tufa-labs-duck-harness-milestone-2)
- [Skyfall game generator](https://github.com/Skyfall-Research/arc-agi-3-games)

Cross-competition evidence:

- [Lux AI Season 3 first place](https://www.kaggle.com/competitions/lux-ai-season-3/discussion/569562)
- [Lux AI Season 3 fourth place](https://www.kaggle.com/competitions/lux-ai-season-3/discussion/569928)
- [Maze Crawler first place](https://www.kaggle.com/competitions/maze-crawler/discussion/717120)
- [Kore 2022 rules-based first place](https://www.kaggle.com/competitions/kore-2022-beta/discussion/317737)
- [Autonomous Agent official failure list](https://www.kaggle.com/competitions/autonomous-agent-prediction-beta/discussion/723907)
- [Autonomous Agent third place](https://www.kaggle.com/competitions/autonomous-agent-prediction-beta/discussion/737407)
- [AI Agent Security cost analysis](https://www.kaggle.com/competitions/ai-agent-security-multi-step-tool-attacks/discussion/739322)
- [AIMO first-place tool-integrated reasoning](https://www.kaggle.com/competitions/ai-mathematical-olympiad-prize/discussion/519303)
- [AIMO second-place reward-model voting](https://www.kaggle.com/competitions/ai-mathematical-olympiad-prize/discussion/518964)
