# H64: Deterministic CURRENT Summary Repair

> Online-base blocker: H64 inherits adaptive-floor v1, whose scoring submission
> `57746633` returned `0.00`. H64 is a local mechanism result only. H65 is the
> de-adapted package for further validation.

Registered at `2026-10-29 05:19 Asia/Shanghai`.

## Candidate

- Directory:
  `kaggle_kernels/arc3_adaptive_floor_handoff_current/`
- Kernel:
  `intoxicatinglips/arc3-memory-v3-adaptive-floor-handoff-current`
- Control: H63 handoff summary
- Notebook SHA-256:
  `d660e4d8f51252f57a550005ad42e3f945c7859398bc7ffc13737f49b9c23116`
- Notebook bytes: `677,208`

H64 preserves the H63 summary prompt and repairs only the generated CURRENT
line using harness runtime metadata:

- latest level;
- latest end-action number;
- run-complete / level-advanced / level-reset / same-level status;
- latest executed action.

If CURRENT is absent, a deterministic line is prepended. If CURRENT exists,
missing level/step metadata and contradictory progress wording are repaired in
place. Non-status evidence written by the model remains in the line. Stale or
incomplete runtime summaries are ignored.

## Simulation evidence

Applied deterministically to recorded H63 outputs:

| Panel | Fact recall delta | Bootstrap 95% | Length delta |
|---|---:|---:|---:|
| dev 10x4 | **+1.95pp** | `[+0.59pp, +3.40pp]` | `+15.9` chars |
| holdout 25x1 | **+5.33pp** | `[+1.00pp, +11.00pp]` | `+18.8` chars |
| startup base 10x4 | **+2.17pp** | `[0.00pp, +5.00pp]` | `+16.8` chars |

Field coverage is non-decreasing. The 900-character pass rate is unchanged on
all panels. After repair, the automated audit finds zero missing CURRENT
level/step fields and zero progress-status contradictions on all three panels.
This simulation reconstructs runtime metadata from audited checkpoint facts; it
is not a production full-game result. The startup-base interval touches zero,
so its fact-retention gain is directional rather than a standalone promotion
gate.

## Safety properties

- summary prompt and model request are unchanged from H63;
- no additional model generation;
- stale or incomplete runtime summaries do not trigger repair;
- model-authored mechanics, hypotheses, and plans are retained;
- all runtime fields are bounded and deterministic;
- H60 replacement, H59 boundaries, adaptive floor, memory, scheduler, and
  gameplay policy are unchanged.

## Pre-registered evaluation

Run H63 control and H64 treatment on the exact ten-game panel, one pass each,
then compare:

- summary CURRENT exactness;
- fact/field coverage;
- summary length and repeated facts;
- action starvation and summary acceptance;
- paired score, completed levels, and full wins.

## Kill rule

Reject H64 if any summary is malformed, if runtime metadata is stale but still
injected, if summary length grows materially beyond the simulation, if action
starvation appears, or if any completed level or full win is lost.

## Status

Builder, unique anchors, patched-source compile, packaged runtime helper,
module/source parity, package validator, and both simulation gates pass. No
kernel push, remote dev, or submission exists.
