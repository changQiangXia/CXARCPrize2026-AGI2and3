# H59: Rolling Semantic Compaction

Registered at `2026-10-29 Asia/Shanghai`.

## Defect

The adaptive controller reduces context under pressure, but ordinary history
eviction still removes a chronological span of messages. Long reasoning, tool
results, failed hypotheses, and level-transition evidence can disappear even
when a short semantic digest would have preserved what mattered.

Public discussion `752191` reports an especially large harness effect:

| Four-game method | Mean RHAE |
|---|---:|
| direct truncation | 9.24 |
| summary compaction | 63.08 |

The same post reports that native reasoning replay improved further to 71.83.
The effect is single-run, comes from Gemini 3.8 Flash rather than
Qwen3.8-Flash-Next, and has one replaced-run caveat. It is therefore a strong
mechanism lead, not transferable score evidence on its own.

The high-vote Tufa write-up `717133` independently names context compaction as
one of the main directions for improving the Duck harness, which motivated the
implementation already present in the frozen patch.

The public implementation was reviewed at `persistgym` commit
`a1d0e6195b64003b6554bffd68f3c88cb0ac9143`. Its rolling-summary profile uses
a 175k trigger in a 1,048,576-token context (ratio `0.166893`), zero recent
tokens retained, and immediate transcript replacement. The counted S1 runs
made 120 compactions over 758 steps.

The public S1 runs compacted once every 6.3 actions. Applying the historical
request-growth proxy to our ten-game runs, `8,192` yields about 26.7 attempted
summaries per game, close to the public rate of 30 per game. H59 therefore uses
`8,192` but intentionally does **not** enable immediate replacement; H60 is the
separate public-parity replacement arm.

## Existing implementation

The frozen patched harness already contains:

- a scheduled rolling-summary request;
- a summary control-message tag preserved across trimming;
- a drain mode that can stop at a summary boundary;
- an opt-in mode that lets a summary replace earlier history;
- transcript output for every accepted summary.

The current candidate leaves this mechanism disabled.

## Candidate

- Directory: `kaggle_kernels/arc3_adaptive_floor_semantic_compaction/`
- Kernel:
  `intoxicatinglips/arc3-memory-v3-adaptive-floor-semantic-compaction`
- Notebook SHA-256:
  `b2ddfa80b6064ef11285c4e941863649d8317b1bc7dad04a3c1691271e8637e1`
- Control: H58 dead-reasoning candidate

Additive environment:

```text
ARC3_SUMMARY_INTERVAL_TOKENS=8192
ARC3_SUMMARY_TURN_CONTEXT=1
ARC3_DRAIN_STOP_AT_SUMMARIES=1
ARC3_SUMMARY_REPLACES_HISTORY=0
ARC3_SUMMARY_ENABLE_THINKING=0
ARC3_SUMMARY_MAX_GEN=12288
```

This is the conservative form:

- no immediate replacement of all history;
- a summary becomes an eviction boundary only after a usable digest exists;
- normal budget and image control remain unchanged;
- summarization is scheduled from appended context, not model discretion.
- summary thinking is disabled and its output cap is explicitly frozen at
  12,288 tokens; public successful summaries stayed below 3,073 tokens.

## Expected exposure

The matched adaptive dev consumed 1,417,793 completion tokens over ten games,
about 141,779 per game. A coarse request-log exposure proxy sums positive
consecutive prompt-token growth and divides by 8,192:

| Run | Proxy summary intervals |
|---|---:|
| adaptive floor, 10 games | 267 |
| startup control, 10 games | 294 |
| combined, 20 game-runs | 561 |

This is about 28.1 attempts per game-run. It is not an exact trajectory replay
because retries, image changes, and context resets can inflate or hide
individual increments.

One or two games may spend extra wall-clock time on summaries. The experiment
must therefore report actions and completed levels, not only prompt-token
savings.

## Pre-registered evaluation

- Exact ten-game matched H58 control.
- Primary process metrics:
  - accepted, rejected, truncated, and empty summaries;
  - summaries present at each drain boundary;
  - prompt tokens per completed level;
  - actions and wall-clock per completed level;
  - tool-call and completion failures.
- Primary outcome metric: paired mean official per-game score.
- Hard gates:
  - no existing win becomes a non-win;
  - completed levels do not decrease;
  - summary generation does not starve actions or exceed the runtime budget;
  - all accepted summaries remain available in transcripts.

The coarse trigger proxy predicts roughly 267-294 summary attempts for a
ten-game run. The public parity study compacted once every 6.3-6.9 actions.
With about 223 actions per adaptive game, the 8,192 interval projects about
26.7 attempts per game, close to the public S1 rate of 30. The audit must
report actual accepted, rejected, and empty counts.

## Kill rule

Reject if summaries are mostly empty or unusable, wall-clock or action cost
rises without level gain, completed levels regress, or the score direction is
negative after the pre-registered panel. Do not lower the interval or switch to
summary-replaces-history after seeing a near miss without a new experiment.

## Status

Deterministic builder, fail-closed package validator, and runtime switch checks
pass. The actual frozen-harness summary branch appends a usable summary without
replacing history, and the summary-aware trimmer stops at the checkpoint under
contained budget pressure. Summary thinking is explicitly disabled and its
12,288-token output cap is frozen. The candidate is 667,803 bytes.

Matched output auditor:

```bash
python -m src.audit_arc3_semantic_compaction_pair \
  --control <H58-run-dir> \
  --treatment <H59-run-dir> \
  --output <report.json>
```

It checks the complete panel, accepted summaries, fatal markers, completed
levels, lost full wins, and per-game score direction.

No kernel push, remote dev, or competition submission exists.
