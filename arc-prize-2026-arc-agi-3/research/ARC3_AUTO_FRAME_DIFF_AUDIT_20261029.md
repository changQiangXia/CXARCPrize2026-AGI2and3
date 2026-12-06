# ARC3 automatic frame-diff prompt audit

Recorded at `2026-10-29 10:20 Asia/Shanghai`.

## Scope

The audit renders the existing patched TAAF automatic frame-diff prompt over
public Tufa settled frames, grouped by `analysis_step` to approximate one diff
per analyzer turn.

No model inference or Kaggle request occurred.

## Prompt cost

| Metric | Value |
|---|---:|
| Games | 25 |
| Analyzer turns | 1,073 |
| Mean characters | 274.4 |
| Median characters | 247 |
| Maximum characters | 897 |
| Mean estimated tokens | 91.1 |
| Maximum estimated tokens | 299 |
| Budget | 300 |
| Count-only fallbacks | 2 |
| Missing/no-content diffs | 0 |

The renderer's third degradation rung is rarely reached. Most automatic diffs
are two to three short object-change lines rather than a board dump.

## Existing frame_diff usage

The startup-hardened request corpus contains:

- 819 unique tool calls;
- 72 calls whose code invokes `frame_diff()`;
- frame-diff tool usage: `8.79%`;
- highest usage: `sb26` 20 calls, `sc25` 15, `ft09` 10.

Automatic text may eliminate some repeated inspection calls, but this is a
hypothesis. The visual diff image remains enabled in H71, so duplicate
modalities must be tested for distraction and token inflation.

## Decision

H74 is locally validated as a one-variable candidate on H71:

`ARC3_AUTO_FRAME_DIFF=1`

It should be tested only after H71, and it is not part of H72 or H73.

Raw artifact:

`research/ARC3_AUTO_FRAME_DIFF_AUDIT_20261029.json`
