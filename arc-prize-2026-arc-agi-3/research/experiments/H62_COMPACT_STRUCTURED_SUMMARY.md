# H62: Compact Structured Summary

Registered at `2026-10-29 Asia/Shanghai`.

## Why H61 was rejected

The original H61 structured prompt improved retention on a controlled local
surrogate but violated the pre-registered length gate:

- fact recall improved `+7.78pp`;
- field coverage improved `+14.29pp`;
- mean summary length rose `61.97%`, versus the allowed 25%.

The small model repeated plan and timer facts in one case. H61 therefore
remains an experiment artifact and is not a dev candidate.

## Candidate

- Directory:
  `kaggle_kernels/arc3_adaptive_floor_compact_summary/`
- Kernel:
  `intoxicatinglips/arc3-memory-v3-adaptive-floor-compact-summary`
- Notebook SHA-256:
  `fe3edd8afaab98d79f9e578d801441c0929c395b2de2b5f5ca8f5e1f96a54f3d`
- Control: H60 semantic-replacement
- Treatment: compact structured summary prompt

The summary contract requires:

- 7-10 concise bullets and no narrative wrapper;
- current level/action;
- verified mechanics with evidence;
- refuted alternatives;
- unresolved hypotheses;
- active plan and next probes;
- counters, cooldowns, budget, and irreversible state;
- observation-versus-assumption separation;
- no repeated facts or raw board dumps;
- hard target below 900 characters.

The prompt explicitly overrides the generic “length is not a problem” sentence:
field completeness is mandatory, elaboration is not.

## Local surrogate evidence

Against the generic summary prompt on four controlled histories:

| Metric | Delta |
|---|---:|
| exact fact recall | `+10.56pp` |
| field coverage | `+7.14pp` |
| mean summary chars | `-11.55%` |

The compact prompt also beat original H61 on fact recall and brevity, though
not on the heuristic field regex.

## Pre-registered evaluation

- Exact ten-game H60 control.
- Primary process metrics: summary fields, exact fact retention when manually
  auditable, summary length, actions/wall-clock per completed level.
- Primary outcome metric: paired mean official per-game score.
- Hard gates: no lost wins, no lower completed levels, no material summary
  inflation, no starvation, and replacement must be observable.

## Kill rule

Reject if summaries are mostly unusable or repetitive, exceed the compact
length envelope, lose levels/wins, or starvation appears.

## Status

Builder, unique-anchor patch, patched-source compile, package/runtime checks,
local Qwen3-1.7B surrogate gate, and paired-auditor setup pass. The notebook is
670,981 bytes. No kernel push, remote dev, or competition submission exists.
