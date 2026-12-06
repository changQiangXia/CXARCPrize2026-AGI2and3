# H74: H71 plus automatic textual frame diffs

Registered at `2026-10-29 10:20 Asia/Shanghai`.

## Candidate

- Directory:
  `kaggle_kernels/arc3_length_stub_scoring_auto_diff/`
- Kernel:
  `intoxicatinglips/arc3-memory-v3-length-stub-scoring-auto-diff`
- Control: H71
  `intoxicatinglips/arc3-memory-v3-length-stub-scoring-prompt`
- Notebook SHA-256:
  `ee008c590d6c1a1039e46f73b13c96a46beaab37c1cba3fccc635fef6f703a10`
- Notebook bytes: `621,162`

H74 preserves H71 and enables:

`ARC3_AUTO_FRAME_DIFF=1`

The frozen harness keeps the existing `ARC3_AUTO_FRAME_DIFF_BUDGET=300`. It
adds a compact, deterministic object-level diff section to each analyzer opener
after the first turn. The per-action Python `frame_diff()` tool and visual diff
image remain available.

## Evidence

Public `arc-skill` uses a worded transition story after each action and reports
strong frontier-model results. H74 uses the project's own existing diff
renderer rather than importing that runtime.

Local public-Tufa proxy over 25 games and 1,073 analyzer turns:

- mean `274.4` characters;
- median `247` characters;
- max `897` characters;
- mean estimated `91.1` tokens;
- max estimated `299` tokens under the 300-token budget;
- only `2` count-only degradations and no missing diffs.

Existing startup-hardened request logs contain 819 unique tool calls, of which
72 (`8.79%`) explicitly invoke `frame_diff()`. Automatic text can replace some
of those round trips, but may also duplicate the existing visual diff.

## Validation

All 31 fail-closed checks pass:

- H71 unchanged;
- only title and activation cell `22` differ;
- `ARC3_AUTO_FRAME_DIFF=1` appears once;
- the default 300-token budget is not overridden;
- scoring prompt, length retry, and dead-reasoning stub remain exact;
- summary and adaptive control remain absent;
- solved memory, harness patch, and gameplay policy spans remain exact;
- local patched `ToolAgent` rendering grows from 13,750 to 14,093 characters
  and contains the auto-frame-diff contract exactly once;
- metadata is private/offline/RTX/pinned-BYOD and no submission call is
  present.

## Matched evaluation

Control: H71.

Treatment: H74.

Plan:
`research/experiments/plans/arc3_scoring_prompt_vs_auto_diff_dev_1p.json`

Launcher dry-run:

```bash
python -m src.push_arc3_matched_dev --mode length-stub-scoring-auto-diff
```

Reject if a full win or two or more levels are lost, token inflation is not
offset by score/action-efficiency gain, or the model continues making the same
`frame_diff()` calls without using the automatic summary.

## Status

Ready for a future explicit dev approval. No push, remote dev, or competition
submission exists.
