# ARC-AGI-3 Public Evaluation Research

Date: 2026-10-22 UTC

## Scope

This research used the NVIDIA Kaggle workflow to inspect the cached public
discussion corpus, public Kaggle dataset metadata, and linked public GitHub
artifacts. It made no Kernel run, no submission, and no polling of the active
development run.

Question: can public material close the local evaluation gap for trajectory
replay, score analysis, scheduler experiments, and local fine-tuning?

Answer: substantially yes, but no single public artifact is a complete hidden-set
proxy. The useful combination is:

1. complete public replay data from the Tufa Duck example;
2. exact public environment code already present locally;
3. the official RHAE implementation and scorecard;
4. small CC0 trajectory/evaluation datasets for fine-tuning experiments;
5. the controlled-evaluation lessons reported by other competitors.

## Best source: Tufa Duck complete example run

Source:

- [Tufa Labs Duck harness](https://github.com/Tufalabs/duck-harness)
- [Complete 25 x 20 example run](https://github.com/Tufalabs/duck-harness/tree/main/example-run)
- [Public technical write-up](https://www.kaggle.com/competitions/arc-prize-2026-arc-agi-3/discussion/717133)

The example is one complete benchmark run over 25 public games with 20 passes
per game: 500 trajectories in total. The published summary reports 68,682
actions, 29,599,016 generated tokens, 6h 10m of job wall-clock time, mean score
`1.60`, median score `0.07`, and no complete-game wins. The repository contains:

| Artifact | Count | Size | Useful fields |
|---|---:|---:|---|
| `benchmark.json` | 1 | 16.5 MiB | 500 game runs, actions, per-action generated tokens, wall-clock seconds, levels, scores |
| `artifacts/*_events.jsonl` | 500 | 1.72 GiB | board states, action names, score/level transitions, batch metadata, analysis steps |
| `transcripts/*.txt` | 500 | 511 MiB | full model/tool traces |
| prompt snapshots | 500 | Included in repo | rendered model input and tool schema |
| diagnostics and solver analysis | Many | Included in repo | per-game and per-run visual analysis |

The full example directory is about `2.78 GiB`. This is practical to mirror
locally once, but the repository has no explicit root license file. The TAAF
code is described as MIT in public write-ups, while the example-run data does
not state a separate license. Use it as a locally analyzed public reference and
do not redistribute the example-run data until the license is clarified.

What it solves:

- exact trajectory schema for local replay;
- action/token/wall-clock accounting for a scheduler simulator;
- repeated-pass variance analysis;
- per-game and per-level state transitions;
- complete model/tool traces for studying early failure and budget loss.

What it does not solve:

- it uses Qwen3.6-27B-FP8, not the current Qwen3.8-Flash-Next D-prime stack;
- it is one shared 500-trajectory job, not independent competition reruns;
- it cannot reveal hidden-game behavior;
- logged actions cannot provide counterfactual outcomes for a different model
  action unless the exact local environment and model are replayed.

## Official scoring and local-development sources

The official [ARC-AGI-3 benchmarking harness](https://github.com/arcprize/arc-agi-3-benchmarking)
is MIT-licensed and provides provider-neutral and provider-adapter harnesses
with the same games, actions, limits, and scoring. The
[official Kaggle starter](https://github.com/arcprize/ARC-AGI-3-Kaggle-Starter)
documents the local `play-local` path and the official game engine as the first
development loop.

The official [human-performance release](https://arcprize.org/blog/arc-agi-3-human-dataset)
states that the public demo dataset contains **342 human step-by-step replays**
for the 25 public environments. It also records an important scoring update:
the baseline used for RHAE is now the **median human per level**, not the
second-best human, and the per-level cap is 115. This is authoritative for the
score semantics and supersedes any stale local note that describes the baseline
as the second-best player.

The official public-demo download short link returned HTTP 429 during this
research and was not retried. The official blog and replay IDs remain available;
the Kaggle `GT Replays` dataset is only a fallback derived artifact, not a
replacement for the official 342-replay corpus.

On 2026-10-25 the CC BY 4.0 Kaggle fallback was downloaded once and
structurally audited. It contains 25 continuous public-game sessions, not 342
independent human replays. See `research/ARC3_GT_REPLAY_AUDIT_20261025.md`.

## Current-family development artifact

The [Apache-2.0 rellik13 Milestone 2 repository](https://github.com/LohitSiriki/arc-agi-3-milestone2-solution)
includes a local `run/` directory for all 25 public games at a 20-minute
interactive budget:

- one `benchmark.json`;
- 25 game histories with per-action token and wall-clock data;
- 25 prompt and transcript snapshots;
- SGLang and scheduler logs;
- one `score.json`.

The run artifact reports mean final score about `6.888` with one pass per game;
the README self-reports a public LB of `22.53`. It is not a multi-pass validation
set. It is useful current-family evidence for schema, scheduler behavior, and
qualitative traces.

The same write-up reports that a 25-game practice score of `37` led to LB
`9.98`, while another practice score of `32` led to LB `13.40`. Those are
self-reported single observations, but they reinforce that public-game
practices are not a leaderboard estimator.

The [Daniel Franzen Milestone 2 write-up](https://github.com/da-fr/arc-agi-3-solution/blob/main/WRITEUP.md)
reports that its scheduler decay was calibrated from 725 observed level
attempts across four earlier runs: 557 completed and 168 unfinished. It also
reports improved context reuse and that larger history mattered more than
additional prompt guidance in its setup. These are stronger local-evaluation
leads than generic stagnation messages.

## Public Kaggle datasets

### Winning agent trajectories for SFT

- [Dataset](https://www.kaggle.com/datasets/justforgags/arc3-sft-trajectories)
- License: CC0
- JSONL size: about 1.9 MB (download archive is about 0.3 MB)
- One JSONL file: `sft_conversations.jsonl`
- Actual content: 22 conversations covering 12 anonymized games; 20 have one
  solved level and 2 have two solved levels
- Format: OpenAI-style system/user/assistant/tool messages, including 395 tool
  calls

This is useful as a small STaR/rejection-SFT pilot, not as a broad training
corpus. It is too small and too low-level to train a general ARC3 solver by
itself.

### Duck offline eval logs

- [Dataset](https://www.kaggle.com/datasets/justforgags/duck-eval-results)
- License: CC0
- Size: about 243 KB
- Actual content: one 25-game benchmark pass and a summary
- Four games reached at least one level in this run

The dataset description explicitly warns that public `total_levels` does not
predict the hidden leaderboard. It is useful as a schema example and a sanity
check, not as a validation set with hidden-set predictive power.

### Fine-tuning adapter

- [Dataset](https://www.kaggle.com/datasets/justforgags/arc3-duck-lora-sft)
- License: CC0
- Size: about 339 MB
- Base: Qwen3.6-27B, multimodal architecture
- Released with merge/serve notes and a train metadata file

The adapter is a useful reference for the private fine-tuning path, but it is
not a drop-in fit for Qwen3.8-Flash-Next and has no independent hidden-score
evidence from us.

## Offline harness and viewer

The public [ARC3 Offline Agent Evaluation and Recording Viewer](https://www.kaggle.com/competitions/arc-prize-2026-arc-agi-3/discussion/687648)
describes an offline evaluator that runs an agent through the official
`main.py` path and writes:

- recordings;
- `summary.csv`;
- `summary.txt`;
- `scorecard.json`;
- `run.log`.

This is the right integration pattern: use the official command path and
artifact format rather than a custom simulator for runtime validation.

## What the public experiments imply

The [controlled harness experiments](https://www.kaggle.com/competitions/arc-prize-2026-arc-agi-3/discussion/743723)
report that:

- repeated runs of an identical build have a wide score spread;
- per-game outcomes are close to bimodal;
- one run resolves only large effects;
- stable-game subsets are more informative than volatile games;
- every added layer must be checked for actual activation in logs and tool
  traces;
- local engine replay can align stuck and successful trajectories state by
  state;
- simple stagnation, repetition, and action-count signals become obvious too
  late to prevent most failures.

The [animation experiment](https://www.kaggle.com/competitions/arc-prize-2026-arc-agi-3/discussion/734369)
found a public A/B mean improvement of `+1.4%` with `p=0.92` over 6 games x 4
passes, while the private result was better. It also found tokens are the real
budget: more tokens per action mechanically reduced the number of actions under
the wall-clock cap. A promising private result without a local mechanism is
therefore not reliable.

The [lexicon view experiment](https://www.kaggle.com/competitions/arc-prize-2026-arc-agi-3/discussion/746295)
reported 42 versus 40 completed levels on a 10-game matched run, while identical
notebook copies ranged from about 21 to 29 LB. This is another warning against
treating a small public or private delta as confirmed.

The [leaderboard variation analysis](https://www.kaggle.com/competitions/arc-prize-2026-arc-agi-3/discussion/745062)
reported mean `25.77`, standard deviation `3.93`, and median `26.19` over copied
submissions. Those numbers are specific to that notebook and time window, but
they establish that single-run LB comparisons are too noisy for small deltas.

## Recommended local design

### Tufa-derived replay corpus

Use the complete Tufa example run as the first external calibration corpus:

- cache `benchmark.json` locally first (16.5 MiB);
- cache a stratified subset of events and transcripts before attempting the
  full 2.78 GiB mirror;
- preserve the raw schema and compute a canonical `TrajectoryRecord`;
- retain action, tokens, wall-clock, level, score, board hash, and batch fields.

The full event corpus is useful for scheduler simulation. It is not sufficient
for action-level counterfactuals because the recorded next state belongs to the
actual action taken.

### Three local panels

Once the D-prime public data is combined with the Tufa calibration corpus, use
three locked panels:

1. **Screening panel**: a small, high-signal subset of stable and responsive
   games for fast single-variable checks.
2. **Full public panel**: all 25 public games with paired repeats.
3. **Hard-tail panel**: never-solved and volatile games, used only to reject
   regressions rather than to tune a single game.

Panel membership must be fixed before candidate results are inspected. A game
used to train a learned policy cannot appear in the acceptance panel.

### Repeat budget

The Tufa 20-pass data shows that pass-level resampling from the same run gives:

| Passes sampled | Mean rank correlation with 20-pass mean | Top-5 overlap |
|---:|---:|---:|
| 1 | 0.698 | 0.566 |
| 2 | 0.812 | 0.659 |
| 4 | 0.880 | 0.750 |
| 8 | 0.921 | 0.816 |
| 10 | 0.933 | 0.845 |
| 20 | 0.957 | 0.918 |

These are within-job resampling estimates, so they are optimistic about
cross-job variance. They still imply a practical protocol:

- 4 passes: coarse screening only;
- 8 passes: minimum for a serious local finalist;
- 16-20 passes: use when deciding between close candidates or when the
  estimated gain is near the noise floor;
- exact environment + shadow model results must never be presented as hidden-LB
  estimates.

### Fine-tuning pilot

Use the CC0 SFT trajectories as a small pilot with game-disjoint splits. The 22
conversations are enough to test the training/serving contract, not enough to
claim a general agent improvement. Any promoted adapter needs:

- assistant-token-only loss;
- a held-out-game evaluation;
- paired full-panel comparison after merge;
- a check that model behavior actually changes in tool traces;
- confirmation that token inflation does not cancel completion gains.

## Second-pass omission audit

### ARC3 human GT replays

- [ARC AGI 3 GT Replays](https://www.kaggle.com/datasets/jihangli1121/arc-agi-3-replays-v1)
- License: CC BY 4.0
- Download is about 182 MB; extracted size reported by Kaggle is about 808 MB
- Content: public web-app replay JSONL for the 25 public games, one human
  exploration record per game, roughly 150-1500 actions each
- Includes RESET and GAME_OVER transitions, so these are not only winning
  trajectories

This can support human-state analysis, action-cost estimation, and possibly
imitation experiments. It should not be mistaken for a solved-trajectory SFT
set, and its use must be checked against the competition rules before training.

The official blog supersedes the count implied by this single-replay scraped
dataset: use the official 342-replay public release when it is available.

The public discussion asking whether hidden-game `baseline_actions` is visible
and usable by agents has no authoritative answer in the cached thread. Until the
competition rules settle it, the safe design is to expose baseline actions only
to the scorer, never to the agent or policy.

### H-ARC is not ARC3 data

The [H-ARC repository](https://github.com/Le-Gris/h-arc) is a large human
behavior dataset for static ARC-AGI tasks. It is CC0 and useful methodologically,
but it contains static-grid action traces, not ARC-AGI-3 interactive games.
It must not be mixed into ARC3 evaluation as if it were game replay data.

### Local playground

[ARC-AGI-3 Playground](https://github.com/InexperiencedMe/ARC-AGI-3-Playground)
provides simpler offline/online modes, local recordings, and a submission path.
It is a useful reference for local harness ergonomics. The GitHub repository has
no detected license, so use it as a reference unless licensing is clarified.

### Fixed-holdout evidence from the Samrish bundle

The public
[ARC-AGI-3 Samrish Skills Bundle](https://www.kaggle.com/datasets/samrishb/arc-agi-3-samrish-skills-bundle)
has no declared license and should be used as a hypothesis source only. Its
documented measurements are valuable:

- 17 tune games: mean `0.177`, 2 level clears
- 8 fixed holdout games: mean `0.005`, 3 games reached level 1, none finished
- tune-to-holdout transfer ratio: approximately `0.03`
- a policy learned from dev-game frames transferred almost no action-ranking
  advantage to held-out games

It also reports a real HUD trap: a one-pixel-per-action counter was treated as
progress and consumed roughly 12,000 actions across its holdout. The fix used a
general statistical test rather than game IDs. Its fixed holdout was chosen
before results and never redrawn.

The bundle directly warns that local game source exposes capabilities the
graded gateway does not:

- `copy.deepcopy(game)` for free snapshots and rewind;
- `_get_valid_actions()` including concrete legal click coordinates;
- `baseline_actions` used by the scorer.

Any local evaluator that uses these powers must label the result as an upper
bound, not a hidden-set proxy.

### Other public artifacts

- [ARC-AGI-3 Game Rules](https://www.kaggle.com/datasets/magicsword001/arc-agi-3-game-rules)
  is a 27 KB CSV with unknown license. Its English `bp35` row duplicates the
  `ar25` description while its Japanese row is different, so it is not reliable
  ground truth.
- [clarelaurent/arc-agi-3](https://www.kaggle.com/datasets/clarelaurent/arc-agi-3)
  is a 385 MB Apache-2.0 dataset with no description, no tags, and no useful
  file manifest in the public metadata response. It cannot be classified as an
  evaluation or training resource without a large blind download, so it is not
  part of the proposed path.
- [mining validation](https://www.kaggle.com/datasets/darkun1c0rn/arc-agi3-mining-validation)
  validates game-specific steppers and a `s5i5` solver, but does not provide a
  general evaluator and declares no license.
- [Fable analytical handbook](https://www.kaggle.com/datasets/leoprovorov/arc-agi-3-fable-harness-analytical-handbook)
  is Apache 2.0. The notebook is primarily a harness patch plus the official
  benchmark path; the artifact does not establish an independent score.
- [anti-stall bundle v3](https://www.kaggle.com/datasets/defiaudit/agi3-taaf-bundle-v3)
  is CC0 and contains a progress supervisor, but its public description reports
  a low live score and many zero games. It is evidence that prompt-level anti-
  stall rules alone are not enough, not a candidate to copy blindly.

### Fine-tuning risk

The public
[Qwen training discussion](https://www.kaggle.com/competitions/arc-prize-2026-arc-agi-3/discussion/748593)
reports that SFT/RL on Qwen3.8-Flash-Next was unstable because of its MoE
structure, while Qwen3.8-27B trained more reliably. This is an unconfirmed
single-user report, not an experiment. It argues for:

- testing the training stack on a dense pretrained checkpoint first;
- separating model-training changes from inference/runtime changes;
- keeping Flash-Next as the frozen serving baseline until a stable local
  adaptation recipe exists.

The current-family rellik13 write-up separately reports a small LoRA trial on
Qwen3.8-27B that scored badly and a public fine-tune that was no better per
token and slower to decode. This is not a general refutation of fine-tuning,
but it rules out treating a small SFT run as an automatic private edge.

### Access limits

The cached discussion corpus ends in the material last refreshed on 2026-10-21.
The environment did not expose the Kaggle token to the skill process, so a
one-page refresh and leaderboard-writeup/kernel APIs were not available. No
retries were made. Public dataset metadata, direct public dataset downloads,
and linked GitHub artifacts remained accessible.

## Decision

Use public material in this order:

1. exact competition environment and score implementation;
2. Tufa complete benchmark/event schema for replay and scheduler simulation;
3. Tufa/Duck diagnostics for score and failure analysis;
4. CC0 SFT data and adapter as a narrow fine-tuning pilot;
5. minimal remote dev only for exact runtime integration.

Do not use the public 25-game mean as a hidden-leaderboard proxy. Use it as a
directional screening instrument with locked panels, repeated passes, and
explicit uncertainty.
