# ARC3 Public Notebook and Discussion Refresh

Recorded:

- UTC: `2026-10-25T10:38:00Z`
- UTC+8: `2026-10-25T18:38:00+08:00`

## Purpose

Check whether work published after the previous public-source audit contains
a deterministic mechanism that is missing from the current candidate family.
No submission status was queried, no kernel was run, and no competition action
was taken.

## Collection

The NVIDIA Kaggle skill cache was refreshed with bounded one-page requests:

- kernels sorted by `dateRun`: 40 fetched, 24 new and 16 updated;
- discussions sorted by `updated`: 40 fetched, 3 new and 37 updated.

A subsequent top-kernel score request returned HTTP `429 Too Many Requests`.
The request was not retried. Recent claims based only on kernel titles remain
unverified. Later, two exact title claims were checked individually:

- `youdocare/the-agi-boys-fork-romantamrazov-35-35`: both public versions are
  `COMPLETE` but have no public LB score;
- `rajrajak99/cprs-arc-agi-3-apex-sota-lb-31-54`: versions scored `27.80`,
  `0.00`, and `0.00`; no version scored `31.54`.

## Recent evidence

### Run noise and capacity

Kaggle discussion `750885` reports two identical Franzen runs at mean `47.30`
and `48.92` on the 25-game offline panel. Per-game score differences had
standard deviation about `24`, and seven games differed by more than 20 points.

Negative results from the same controlled setup:

- 14 active streams: mean `29.90` versus `47.30` after throughput collapsed;
- stopping a level at 110k generated tokens: mean `38.97` versus `48.11`.

This reinforces that score deltas below roughly ten points are not resolvable
from one offline run, and that our current 10-stream/conservative scheduling
configuration should not be changed casually.

### Context compaction, notes, and reasoning replay

Discussion `752191` reports a four-game decomposition with one counted run per
configuration:

- text plus truncation: mean RHAE `9.24`;
- summary compaction: `63.08`;
- compaction without note-taking: `36.32`;
- provider adapter with native reasoning replay: `71.83`.

The intervals are wide, one FT09 baseline repeated at `58.17` and `18.11`, and
the replay result depends on a replaced run. This is a clue, not promotion
evidence.

The local Franzen/TAAF source already contains:

- compaction-friendly note and plan preservation;
- model-visible history compaction;
- explicit `preserve_thinking`;
- backend-dependent reasoning replay keys;
- context-overflow recovery.

Therefore the current candidate should not add another compaction layer without
a specific missing-state audit.

### Animation frames

Discussion `734369` identifies multi-frame responses in 13 of 25 public games.
Its controlled six-game x four-pass A/B measured:

- mean score `+1.4%`, `p=0.92`;
- tokens per action `384 -> 449` (`+17%`);
- all runs hit the wall-clock cap.

The model called the animation tool in 21/24 runs but only 2/181 calls inspected
a genuinely informative animation. The local base already exposes animation
metadata and diff support, so adding a generic animation tool again is not a
new candidate.

### Observation views

Discussion `746295` reports that a lexicon view was read by the model but had
no observable score effect on the same Franzen base. Offering a richer view is
not sufficient unless the model uses it at the right decision.

### Optimal-route training warning

Discussion `752014` confirms the local conclusion from the 25-game optimal
route corpus: optimal routes contain no probing, contradictions, or recovery.
Naive SFT on those routes is vulnerable to exposure bias on hidden games.

### Runtime reliability

Discussions after 2026-10-22 contain repeated reports of:

- unchanged notebooks scoring `0.00`;
- model/dataset mount failures;
- slower model loading;
- read-only `/kaggle/tmp`;
- draft sessions stuck while adding data.

These are external incidents rather than candidate evidence, but they raise the
priority of startup and artifact verification before any approved dev run.

## Known verified public scores

The locally archived, score-bearing notebooks include:

| Public source | Public score |
|---|---:|
| `dfranzen` | `34.30` |
| `tantan0327` | `33.55` |
| `jingshuifu` | `33.22` |
| `weitaoguo_form_d1` | `32.61` |
| `heliosli` | `32.60` |
| `dennis6886` | `32.59` |
| `sujanmajhisuzan` | `31.93` |
| `leoprovorov` | `31.73` |
| `lalalia9` | `31.46` |

Recent titles claiming `35.35` and `31.54` were explicitly disproved or left
unsupported by their own version histories. A title is not a score receipt.

## Decision

No new deterministic candidate was found.

- Do not add another generic compaction, animation, lexicon, or notes layer.
- Do not change stream count or introduce a stall cutoff.
- Keep runtime/startup checks independent from model-play scoring.
- The next score-bearing information remains the already packaged P1 top3
  Stage-0 pair, followed by P3b mod-4 only if slots permit.

## Claim boundary

This document records public research and cache state. It contains no remote
dev, submission, polling loop, training, or score claim.
