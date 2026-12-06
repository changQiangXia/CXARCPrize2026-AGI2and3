# ARC3 Public Refresh and Failure-Mode Audit

Recorded:

- UTC: `2026-10-28T16:00:28Z`
- UTC+8: `2026-10-29T00:00:28+08:00`
- Competition: `arc-prize-2026-arc-agi-3`
- Purpose: refresh the public Notebook and Discussion frontier after scoring
  submission `57709835` returned `19.63`

## Collection boundary

This scan used `nvidia-kaggle-skill` with bounded API requests:

- latest 100 competition-scoped kernels, sorted by creation time;
- latest 100 discussions, sorted by creation time, without bulk comment fetches;
- full reads of the high-signal recent discussions and linked public sources;
- exact version-score checks for selected public notebooks.

The refreshed local cache contains:

- 195 kernels, with last-run timestamps through
  `2026-10-28T12:34:32Z`;
- 148 discussions, with creation timestamps through
  `2026-10-28T15:20:13Z`.

No kernel was pushed, no submission was made, and no active run or score was
polled.

## Leaderboard snapshot

The first page of the live leaderboard at scan time began:

| Rank | Team | Public score |
|---:|---|---:|
| 1 | Yi-Chia Chen @ Fields Model | 75.56 |
| 2 | Tufa Labs | 68.91 |
| 3 | Team Turducken | 56.02 |
| 4 | the last dance | 51.51 |
| 5 | yktori | 51.04 |
| 6 | mtg | 50.37 |
| 7 | NVARC3 | 48.84 |

The top scores moved upward after the prior snapshot, while the best accessible
public notebook source remains in the mid-30s. The leaderboard is a best-of-run
view, not evidence that every top team's fixed model averages at that score.

## Exact public-source evidence

| Public source/version | Verified public score | Interpretation |
|---|---:|---|
| `romantamrazov/the-agi-boys-i-am-better` v83 | **35.35** | Best accessible historical public version found |
| `vickyfym/arc-agi-3-lalalia-final` v1 | **33.94** | Source header says 31.46; version history shows a better later run |
| `dfranzen/arc-agi-3-milestone-2-solution` v1 | **34.30** | Original strong run |
| `dfranzen/arc-agi-3-milestone-2-solution` v3 | **33.68** | Same-family reproducibility check |
| `yongjiehishi/arc3-duck-lab-t06` v6 | **33.78** | Strong public historical run |

No newly created public notebook found in this refresh has verified evidence
above `35.35`.

Recent AGI Boys scores are especially important:

| Version | Public score |
|---:|---:|
| 81 | 30.13 |
| 82 | 18.20 |
| 83 | 35.35 |
| 84 | 29.58 |
| 85 | 28.73 |
| 86 | 29.01 |

Of these six draws, the mean is about `28.50`, and `35.35` is the clear upper
tail. Therefore `35.35` is useful as a source baseline, but it must not be
treated as the expected score of the exact same notebook.

The previously recorded `0.00` for AGI Boys v86 is also no longer the current
version-history value; the refreshed score is `29.01`. This is another reminder
that version scores can be corrected or updated after earlier observations.

## New public evidence

### 1. The local-to-online gap is confirmed across teams

Discussion `753489` reports a deliberately stock Daniel Franzen M2 notebook
with only a 90-minute model-server wait:

- local 25-game benchmark mean: about `47.39`;
- completed public-LB score: `26.16`;
- implied production loss: about 20 points.

This closely matches our own recurring `49-54` local range versus the
`27-30` online range. It is not uniquely caused by our evidence-loop candidate.

The same discussion reinforces that server readiness is real but incomplete:
waiting prevents a dead scorecard, while the hidden-run shortfall remains
large even when the stock policy has enough startup time.

### 2. Startup failures are still active on October 28

Recent public reports agree on three separate failure classes:

- stock Duck/Franzen notebooks often wait only 720 seconds;
- Flash-Next target/draft weights precache for roughly 460 seconds and have
  recently reached health around 700-760 seconds;
- if the benchmark starts at the 720-second ceiling, analyzer calls fail and
  the submission can finish quickly with `0.00`.

Discussion `753007` reports recovering a run from `0.00` to about `29` by
raising the server-startup ceiling. Discussions `753192`, `753522`, and
`753556` confirm that RTX PRO 6000 mounting, slow loading, and zero-score
incidents were still being reported through October 28.

The public source release for accepted checkpoint `57586341` also scored
`27.05` using the stock Franzen gameplay policy plus an entry-lifecycle
supervisor:

<https://github.com/Jayant-kernel/arc3-entry-lifecycle-release>

Its contribution is execution reliability, not evidence of a better gameplay
policy. Its accepted score is in the same band as the stock notebook.

Our KA/GW startup hardening is therefore still justified. It is not a scoring
improvement and should never be presented as one.

### 3. Ten streams remain the safe operating point

The public negative-result study in discussion `750885` changed only:

- active streams from 10 to 14;
- server maximum requests from 10 to 14;
- CUDA graph decode batch from 10 to 14.

On 25 public games x 2 passes:

- 10-stream baseline mean: `47.30`;
- repeated unchanged baseline mean: `48.92`;
- 14-stream mean: `29.90`;
- baseline won 17 games, 14 streams won 7;
- baseline sustained about 600-620 generated tokens/second;
- 14 streams decayed toward roughly 280-344 tokens/second late in the run.

`vickyfym/arc-agi-3-lalalia-final` independently reports that 12 streams looked
neutral on public games but cost roughly 7-8 hidden points. This is consistent
evidence to retain 10 streams.

### 4. Prompt compaction also failed hidden transfer

The Lalalia source explicitly reports that compacting per-turn prompts was
neutral on public games but cost roughly 7-8 hidden points alongside the
12-stream experiment. The strongest published form keeps Franzen's prompt and
serving configuration and adds only cache-safe solved-level memory.

Implication: public-game neutral is not an acceptance criterion. Any prompt
compaction must beat the control on a repeated, representative panel and
remain safe at context trims.

### 5. The scoring bottleneck is completion, not action efficiency

The public oracle-calibration notebook locates optimal action counts for all 25
public games and reproduces the official score formula on 100/100 runs.

Its measured decomposition of a `47.39` benchmark is:

| Component | Headroom |
|---|---:|
| Completion loss | **50.30 points** |
| Efficiency loss | **2.30 points** |

Even playing every completed level in the optimal number of actions would raise
the benchmark only from `47.39` to `49.70`.

Two repeatable waste patterns were identified:

- cyclic re-clicking of identical coordinates, especially palette cells;
- identical retry plans separated by RESET.

No-op guards can address these, but their theoretical score ceiling is small.
The dominant work must increase the number and difficulty of completed levels.

### 6. Single-run evaluation cannot select a finalist

Public evidence establishes two variance scales:

1. Across hundreds of one-draw online copies of stock Franzen, mean `25.77`,
   standard deviation `3.93`, median `26.19`.
2. Two local 25-game x 2-pass repeats of identical code had run means `47.30`
   and `48.92`; per-game score difference standard deviation was `24.0`, and
   the standard error of a run mean was about `4.8`.

Consequences:

- our ten-game dev mean has poor resolution and can reward public-game
  overfitting;
- a single online score is only a draw from a wide distribution;
- arms need repeated complete-panel runs, with per-game completion and
  low-tail behavior retained, not just one aggregate mean;
- version `35.35` is not a stable target by itself.

### 7. Solved-level memory is the strongest accessible single mechanism

The public solved-level-memory patch:

- records actions and the winning reasoning tail after a level clear;
- asks for one durable `Rule for level N:` line;
- pins a compact block at the end of the system prompt;
- refreshes it only when a history trim already forces a cache re-read;
- reports a 94.3% cache-hit rate and unchanged throughput.

Its verified public version reached `33.94`. This is more credible than adding
many simultaneously active prompt, vision, and guard mechanisms whose isolated
effects are unknown.

## What this says about submission 57709835

The `19.63` score is weak and sits below the stock Franzen sample mean, but it
is only about `1.6` historical one-draw standard deviations below `25.77`.
Therefore, with one run, we cannot attribute the full drop to any one of:

- ten-game dev-selection bias;
- evidence-loop or episodic-memory additions;
- startup time lost from the nine-hour budget;
- hidden-game variance and a low-tail draw;
- scoring-only scheduling or gateway differences.

What we can reject:

- local dev mean alone is not sufficient evidence for promotion;
- the evidence loop was not demonstrated active or beneficial in dev;
- adding more unvalidated layers cannot be defended by public-game neutral
  results;
- action-efficiency-only work has a small score ceiling.

## Candidate decision

The next candidate should be conservative and attributable:

```text
strongest observed online lineage
+ stock Franzen / AGI Boys policy profile
+ solved-level memory if its isolated control remains clean
+ KA/GW startup hardening
- evidence loop
- extra episodic playbook
- automatic no-op/death guards unless separately validated
- prompt compaction
- stream count changes
```

The two relevant controls are:

1. exact strongest internal memory lineage with KA/GW only;
2. stock public policy plus solved-level memory and KA/GW only.

Do not combine winner replay, evidence retrieval, death guards, alternative
attention, or extra streams into the first rollback. None currently has
repeated hidden-transfer evidence to offset its complexity.

## Local gate before another remote request

The next local gate should use the complete 25-game public panel, not the
ten-game dev panel:

- at least four passes per arm during screening;
- eight passes for a finalist comparison when time permits;
- report wins/losses/ties by game;
- report completed levels and full-game completions, not only mean RHAE;
- record zero-completion games and the bottom quartile;
- verify that the mechanism actually activates;
- require no crash, missing game, telemetry gap, or startup failure;
- compare against a matched control, never against a historical score alone.

No dev push or scoring submission is authorized by this research.

## Source links

- Stock Franzen control: <https://www.kaggle.com/competitions/arc-prize-2026-arc-agi-3/discussion/753489>
- Startup deadline: <https://www.kaggle.com/competitions/arc-prize-2026-arc-agi-3/discussion/753007>
- RTX infrastructure: <https://www.kaggle.com/competitions/arc-prize-2026-arc-agi-3/discussion/753192>
- Ongoing zero scores: <https://www.kaggle.com/competitions/arc-prize-2026-arc-agi-3/discussion/753556>
- Offline noise and stream negative result: <https://www.kaggle.com/competitions/arc-prize-2026-arc-agi-3/discussion/750885>
- Stock-copy online distribution: <https://www.kaggle.com/competitions/arc-prize-2026-arc-agi-3/discussion/745062>
- Lalalia memory notebook: <https://www.kaggle.com/code/vickyfym/arc-agi-3-lalalia-final>
- AGI Boys notebook: <https://www.kaggle.com/code/romantamrazov/the-agi-boys-i-am-better>
- Oracle calibration: <https://www.kaggle.com/code/cosmorin/arc-agi-3-oracle-calibration-completion-vs-waste>
- Phase 2 validated configuration: <https://www.kaggle.com/code/cosmorin/arc-agi-3-phase2-validated-config-bench>
- Entry lifecycle source release: <https://github.com/Jayant-kernel/arc3-entry-lifecycle-release>
