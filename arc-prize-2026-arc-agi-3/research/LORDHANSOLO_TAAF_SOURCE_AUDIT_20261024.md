# Lordhansolo TAAF Source Dataset Audit

Time:

- UTC: `2026-10-23T19:08:22Z`
- UTC+8: `2026-10-24T03:08:22+08:00`

## Why this source matters

The archived notebook `lordhansolo/built-on-tufa-labs-duck-harness-milestone-2`
v293 is a thin wrapper. Its executable behavior lives in the attached
`lordhansolo/taaf-kaggle-source` dataset. Looking only at the 16 KB notebook
misses the model runner, prompt, tool sandbox, context compaction, serving
configuration, and startup recovery logic.

The exact version used by the scored notebook is preserved at:

`research/vendor/lordhansolo_taaf_v297_20260929/`

The later public head, version 305, is retained separately for post-score
comparison at:

`research/vendor/lordhansolo_taaf_20260930/`

Version 297 contains 87 files and 2,174,063 bytes. Sorted path plus SHA-256
manifest digest:

`da00d98520a8690f8c785b5452513c9671674747647c37b9bf5f214292b6a20e`

## Identity and version distinction

Known exactly:

- Notebook source SHA-256:
  `c8f1b9d615a2bba8565af8de035a7467fd16efd44eaaee406d2468d5e13c5a63`
- Notebook version: `293`
- Metadata-recorded public score: `23.84`
- Archived notebook metadata SHA-256:
  `f5558cacebbdd2e18a09f970d0fa7d7ee04406f5385ebae94608c6f24d7bb52f`
- Dataset metadata ID: `11111117`
- Dataset license: Apache-2.0
- Notebook metadata pins dataset-version source ID `20136740`, runtime source
  ID `20069295`, and model source ID `988540`.
- Dataset version 297 file creation time: `2026-09-29T15:40:34Z`.
- Exact source bundle creation time: `2026-09-29T15:40:25Z`.
- Both repositories in version 297 report commit `d660724`, clean, branch
  `solution-improve-qwen38-flash-next`, subject
  `Set inference to one pass and 14 concurrent jobs`.

The archived version table contains 306 versions: 262 `COMPLETE`, 17 `ERROR`,
and 69 with a numeric public score. Across the whole development history these
69 observations are highly non-stationary (median 2.19, mean 5.215, population SD
6.433, maximum 23.84), so the all-history mean is not a baseline estimate.
The recent plateau is more informative:

- versions 251-306: 12 scored, mean 18.22, maximum 23.84;
- last 40 versions: 8 scored, mean 19.914, median 20.125;
- v291 = 22.24, v293 = 23.84, v298 = 22.16.

This is consistent with a mature 22-24 public-score lineage, not with a 34+
replacement. It does not explain whether the remaining difference is code,
serving, or run variance.

An attempt to archive exact v298 for a source-level 23.84-vs-22.16 comparison
produced no files after 90 seconds, then again after a single 180-second retry.
No further retries were made, so the v298 executable source remains unarchived.

The v293 notebook was created at `2026-09-29T15:40:39Z`, five seconds after
dataset version 297's files were created. The dataset-version source ID in the
notebook metadata and this timestamp identify version 297 as the exact input
snapshot with high confidence.

Version 305 was created the next day at `2026-09-30T13:11:19Z`; it is the
current head and contains later source changes. It is useful for studying
post-score evolution but must not be used to explain the `23.84` result.

## What is in the source bundle

Version 297 is code and configuration, not weights:

- `benchmark_initial.pkl`: 25-game benchmark and solver configuration, 3,877
  bytes; SHA-256
  `2da975f124a650dbfddb0636268e39dcb55458b6960c2224970dada152a02653`
- `deploy_target.pkl`: 723 bytes; SHA-256
  `057faf12b1623b1b5a7ca1cc894a46405731778c2b24c625e056c4d5cb88539f`
- `setup_commands.json`: 75,088 bytes; SHA-256
  `99e577f2a0c61e0d86a9b456ca15c473d2f5dd8ccab2ab6a9496b0fd58878502`
- ARC3-Inference source snapshot, including prompts, tool agent, sandbox,
  metrics, framework, compaction, and model-serving setup
- Tufa ARC-AGI framework source snapshot
- No credentials or model weights

Key source hashes:

- `inference/agent/prompts.py`:
  `60efa89e57263fff6e1971950a34e5c7a923224bad54f1a698abb6d35869f964`
- `inference/agent/tool_agent.py`:
  `5f84b2ddae09272623a6ecd4c7f4f4acee1a314f9496863e437982fd92c7b056`
- `inference/agent/python_tool_sandbox.py`:
  `d355c7f7f0067dca542e32cfaf4dd6c63a4b3e754eb6a3f5c6ede80b9e4ed901`
- `inference/framework/solver.py`:
  `43ae312cc73bdad65f5fd08d42c594d23a3086170b4c5f80d00278b0a34bbeae`

## Runtime configuration

The selected source differs materially from our submitted Franzen/SGLang
lineage:

| Dimension | Our submitted memory lineage | Lordhansolo source |
|---|---|---|
| Serving | Pennyroyal/SGLang v2.5.3 | pinned vLLM nightly `e975732` |
| Model | Intel AutoRound Qwen3.8 + separate drafter | mixed NVFP4/FP8 Qwen3.8 Flash-Next + integrated MTP |
| Concurrency | 10 | 14 |
| Per-game budget | 48 minutes | 3,900 seconds (65 minutes) |
| Image scale | 10x | 4x |
| Analyzer context | 131,072-token configured window in the archived candidate | 127,488 tokens, trim target 81,536 |
| Model max length | lineage-specific | 147,072 |
| Reasoning | candidate-specific ladder | `xhigh`, thinking preserved |
| Sampling | 0.7/0.95/20 | 0.6/0.95/20 |
| Main visual cap | upscale-10 image | 65,536 pixels, exactly a 256x256 board |

The source benchmark contains all 25 official game IDs, one pass, and 14
concurrent jobs. The model/runtime attachments are separate and very large;
this is not a local drop-in replacement for our current candidate.

## Transferable mechanisms

### 1. Probe or plan before action

Exact version 297 says:

> Investigate until your code has a clear probe or plan.
>
> Do not ration tool calls when the state is unclear.

The later post-score version 305 changed this wording to:

> Investigate until your code has a probe or plan that the evidence favors.
> Full certainty is not required to take an action.

Both versions ask the agent to check predictions against observations. The
“full certainty” wording is not evidence from the `23.84` run. Even exact v297
is softer than our mandatory prediction-gated action candidate:

- the source makes prediction use part of the reasoning loop;
- it does not reject every action that lacks a machine-graded prediction;
- it allows continued search only when transition rules were checked against
  observations and no unresolved contradiction undermines the search.

Implication: our mandatory prediction gate remains a valid hypothesis, but its
adoption risk is higher than previously stated. A safer next design is to
**record predictions when supplied and truncate a batch only after a supplied
prediction fails**, then separately measure adoption and completion. Requiring
every paid action to carry a prediction should not be assumed to match the
strong public policy.

### 2. Persistent modules with executable regression tests

The sandbox exposes `save_module`, `load_module`, and `read_module`. A saved
module is rejected unless its tests call module functions and compare against
concrete observed transitions. Constant/tautological tests are explicitly
forbidden. New tests freeze the observations available when they were created.

This is stronger than merely retaining helper functions:

- modules survive level changes and context compaction;
- hypotheses become inspectable code plus counterexamples;
- a contradicted rule can receive its observed counterexample as a test;
- invalid saves are atomic;
- the model can build larger planners from smaller tested modules.

This is the clearest medium-value mechanism to port into a later one-factor
experiment after the visual-token branch.

### 3. Context compaction that preserves intent

The source separates:

- full runtime history available to Python;
- model-visible chat history;
- a one-line `plan` attached to each action;
- a token-estimated compaction target;
- latest saved-module catalog retained while older duplicated catalogs are
  stripped;
- a recent-turn floor and turn-boundary-aware trimming;
- context-overflow recovery followed by a deeper trim.

The public source targets 81,536 request tokens while allowing a 127,488-token
analyzer window and 147,072-token model. This is intentional headroom, not
simple maximum-context filling.

### 4. Richer observation feedback

The source exposes, without raw numeric grids:

- object hashes, boundaries, containment, and adjacency;
- animation frames and a compact animation classification;
- per-action changed-pixel counts inside a batch;
- changed connected regions;
- previous frames and full action history;
- prior game-over runs on the current level;
- plans attached to history entries;
- explicit read-only frame views.

This directly supports counterfactual checks and reduces expensive full-board
printing. It is stronger than a visual-history-only change and should be tested
as one bundle, not mixed into the upscale experiment.

### 5. Serving and runtime hardening

The source includes:

- MTP with three speculative tokens and a 32K draft vocabulary;
- fine-grained prefix caching with a 128-token match unit;
- FP8 KV/indexer cache and BF16 recurrent state;
- 14 schedules, 2,048 batched tokens, and CUDA-graph capture rounded above
  `14 * (1 + 3) = 56` decode tokens;
- CPU offload of `embed_tokens`;
- image processor capped at 65,536 pixels;
- vLLM watchdog with bounded restarts and log-tail capture;
- shard prefetch with page-cache eviction;
- host/cgroup memory telemetry;
- explicit fail-closed runtime/version/patch identity checks.

These are primarily throughput and reliability controls. The source scores
23.84 in the archived version, so the presence of elaborate serving machinery
is not evidence that it beats the current 30.23 submission.

## Post-score changes in version 305

The later head changes `prompts.py`, `python_tool_sandbox.py`,
`grid_view.py`, `framework/kaggle.py`, and the config/archive files. Notable
deltas include:

- the “act without full certainty” prompt wording;
- lower-overhead encoded-grid sandbox transport;
- selector-based pipe writes/reads and tighter process-group cleanup;
- later source commits up to `ca1bd02`.

These are valid candidate ideas, but they were not part of the exact 23.84
snapshot.

## What it changes in our plan

1. **Strengthen the visual-upscale-4 experiment.** This exact high-iteration
   source uses 4x and caps real images at 65,536 pixels. It independently
   supports our P2 choice.
2. **Do not force the mandatory prediction gate into the next candidate.**
   Exact v297 asks for a clear probe or plan instead of a machine-graded
   prediction on every action; v305 later makes that softer policy explicit.
   Preserve our candidate, but compare soft prediction telemetry against the
   hard gate.
3. **Promote tested persistent modules as a later mechanism.** It addresses
   both world-model reuse and context growth without adding another model.
4. **Treat source datasets as executable code.** Full behavior cannot be
   inferred from a wrapper notebook's metadata or dataset names.
5. **Separate exact and follow-up sources.** Use version 297 plus commit
   `d660724` for the 23.84 lineage; use version 305 only for later mechanism
   ideas.
6. **Do not copy the 14-stream constant into the Franzen stack.** The
   `lalalia9` paper-track summary reports that 12 streams looked neutral on
   public simulations but lost roughly 7-8 hidden points.

## Artifacts

- Exact v297 source:
  `research/vendor/lordhansolo_taaf_v297_20260929/`
- Later v305 comparison source:
  `research/vendor/lordhansolo_taaf_20260930/`
- Archived notebook:
  `research/public_arc3/lordhansolo/v293__scriptVersionId-353922905/source.ipynb`
- Exact source commit record:
  `research/vendor/lordhansolo_taaf_v297_20260929/git_status.txt`
- Exact inference configuration:
  `research/vendor/lordhansolo_taaf_v297_20260929/src/ARC3-Inference/configs/inference.json`
- Exact prompt/source:
  `research/vendor/lordhansolo_taaf_v297_20260929/src/ARC3-Inference/inference/agent/prompts.py`
- Exact sandbox:
  `research/vendor/lordhansolo_taaf_v297_20260929/src/ARC3-Inference/inference/agent/python_tool_sandbox.py`
- Exact tool/compaction controller:
  `research/vendor/lordhansolo_taaf_v297_20260929/src/ARC3-Inference/inference/agent/tool_agent.py`
- Exact serving setup:
  `research/vendor/lordhansolo_taaf_v297_20260929/setup_commands.json`
