# ARC-AGI-3 Submission 57641741 Analysis

Score recorded: `2026-10-26T09:16:41Z`

## Receipt

- Submission ref: `57641741`
- Kernel: `intoxicatinglips/arc3-nonregressive-memory-composite`
- Kernel version: `3`
- Profile: `safe`
- Status: `COMPLETE`
- Public score: **`27.83`**
- Submitted notebook bytes: `622457`
- Submitted notebook SHA-256:
  `8ac2075ed5961e60e6c3cb000a8db8b7b91029efbcac4d633cb64cca4e14742e`

The score was reported by the user; the agent did not poll Kaggle.

The current local nonregressive candidate directory has since been rebuilt and
is now `622557` bytes with SHA-256
`5fd02fd17c5dc3456c20013e374c483cbd7710fd9722c0b250f8ab9584701a73`.
That current file has no online score and must not be conflated with submitted
version 3.

## What the result establishes

The submission completed and produced a real competition score. It is:

- `+2.05` above the earlier D-prime submission `57514138` at `25.78`;
- `-2.40` versus the memory-only submission `57567132` at `30.23`.

These are different candidates, so the `-2.40` difference does not isolate the
effect of the safe profile's UCB prior, staged retry, phase-failure memory,
runtime postprocess, tool-risk control, or circuit breaker.

The number `27.83` also exactly matches public `prvsiyan` v16, but that is a
different notebook lineage. The coincidence is not evidence of shared
behavior.

## Noise interpretation

The archived repeated-copy family has mean `25.77` and standard deviation
`3.93`. A `2.40` difference from our memory-v3 result is only
`2.40 / 3.93 = 0.61` standard deviations.

The public `prvsiyan` pair provides another direct warning: nominally the same
recipe scored `27.83` and `30.65` in adjacent versions. A single score of
`27.83` therefore does not justify calling the nonregressive candidate a
confirmed regression.

It also does not establish a gain. Under the skill's evidence rules, an
uncontrolled single-run comparison has no causal promotion value.

## Local-to-online mismatch

The matched one-pass Stage-0 panel favored the submitted safe profile:

| Metric | V3 control | Safe v3 | Difference |
|---|---:|---:|---:|
| Mean RHAE | `49.808` | `54.721` | `+4.913` |
| Completed levels | `47` | `51` | `+4` |

The paired 95% confidence interval was `[-7.545, +19.582]`, so it was always a
safety result rather than evidence of hidden-score non-inferiority.

The larger mismatch is between local and online scales:

- memory-v3 dev mean `49.28` -> online `30.23`;
- safe-v3 dev mean `54.72` -> online `27.83`.

The local panel is easier, uses only ten games and one pass, and does not model
the full hidden scheduling distribution. Its ordering failed to transfer on
this comparison. This is direct evidence that the current 10-game RHAE gate
cannot be used as a score selector.

## Decision

1. Keep memory-v3 `30.23` as the strongest observed online result from this
   older nonregressive lineage.
2. Do not promote or reject an individual safe mechanism from `27.83` alone.
3. Do not spend another scoring slot merely to sample variance.
4. Continue the current AGI Boys v83-derived candidate line, whose public
   baseline (`35.35`) and current frozen cache-safe pair are materially
   different from this nonregressive branch.
5. If the nonregressive branch is resumed, require at least four matched
   screening passes and eight promotion passes, with game-level completion
   outcomes as the decision variable.

## Supported conclusions

- The submission was healthy at the platform level.
- `27.83` is plausible same-family run variance and is not a catastrophic
  failure.
- The result does not prove that the safe composite improved or degraded the
  hidden score.
- The current local gate has insufficient resolution for candidate selection.
- The current best use of this result is to prevent overfitting to a single
  local positive delta, not to justify another blind submission.

## Artifacts

- Receipt: `research/submission_receipt_57641741.json`
- Stage-0 report: `research/ARC3_NONREGRESSIVE_STAGE0_REPORT.json`
- Stage-0 analysis:
  `research/ARC3_SAFE_NOPROG_VS_V3_STAGE0_ANALYSIS_20261026.md`
- Memory-v3 comparison: `research/SUBMISSION_57567132_ANALYSIS.md`
