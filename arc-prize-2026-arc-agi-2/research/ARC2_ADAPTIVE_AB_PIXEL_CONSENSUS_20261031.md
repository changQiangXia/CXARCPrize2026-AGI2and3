# ARC2 adaptive A+B pixel-consensus audit

Recorded:

- UTC: `2026-10-31T08:32:33Z`
- UTC+8: `2026-10-31T16:32:33+08:00`

## Decision

`held_requires_transformed_panel`.

The pixel-consensus rule can be applied to the already deployable local
adaptive Pass A + conditional Pass B candidate pool. It produces a positive
public replay with no known loss, but the bootstrap interval touches zero and
the independent transformed confirmation is not complete.

No model run, Kaggle API request, kernel push, or submission was performed for
this replay.

## Pool

Candidate source:

`kaggle_kernels/candidate_nvarc_adaptive/local_work/full_eval_passA/`

Pass split:

- primary TTT candidates without `.p2`;
- conditional tail candidates with `.p2`;
- incumbent submission `research/submission_local_astra.json`;
- known Astra promotion protected.

This is materially more deployable than mixing two separately generated
full-seed archives. It uses the same two-pass structure already present in the
adaptive candidate.

## Public replay

Canonical rule:

1. take KGMon top two from Pass A;
2. take KGMon top two from Pass B;
3. keep candidates matching incumbent `attempt_2` shape;
4. unweighted pixelwise majority;
5. tie returns the incumbent pixel;
6. keep `attempt_1` fixed.

| Metric | Result |
|---|---:|
| Control | `27.778` |
| Consensus | **`29.861`** |
| Delta | **`+2.083`** |
| Changed outputs | 39 |
| Gained outputs | 3 |
| Lost outputs | 0 |
| Correct replacements | 3 |
| Replacement precision | `7.7%` |
| Bootstrap 95% CI | `[0.000, +5.000]` |
| Probability of positive delta | `0.953` |

Gains:

- `7ed72f31_0`;
- `800d221b_0`;
- `b5ca7ac4_0`.

The gain appears in three fixed task folds:

- fold 0: `+4.839`, two gained;
- fold 2: `+3.571`, one gained;
- other folds: zero delta and zero loss.

## Interpretation

Supported:

1. The rule is deployable using the current adaptive A+B pass structure.
2. It adds three exact outputs with no public loss.
3. It is deterministic and answer-free at inference.

Not supported:

1. Statistical separation from zero, because the lower bootstrap bound is
   exactly zero.
2. Hidden safety.
3. A reason to request dev.

The cross-seed variant with two separately generated full archives has a
higher public result (`+3.333`) and a positive lower bound, but it requires two
full passes and is therefore not directly deployable under the local hidden-run
budget. Its independent transformed test is still running.

## Next gate

The same transformed panel must show either:

- A+B pixel consensus gains an output with no loss against the A control; or
- full-seed pixel consensus passes and a later budgeted A+B approximation also
  passes.

A failure of both kills this postprocessor family for the current cycle.

## Evidence

- `research/ARC2_ADAPTIVE_AB_PIXEL_CONSENSUS_20261031.json`;
- `src/audit_arc2_adaptive_ab_pixel_consensus.py`;
- `src/audit_arc2_pixel_consensus.py`;
- `research/ARC2_PIXEL_CONSENSUS_20261031.md`.

## Final targeted result

Updated UTC `2026-10-31T10:56:36Z`.

The independent A+B overlay produced one true recoverable output under its
seed-X control, `tx1dd56dfa9f_0`. The replacement repaired 6 of the 7 wrong
pixels but retained one error, so the output remained inexact. No other output
was a net X-control gain.

Final decision: `kill_transformed_support_mechanisms`. No screen-confirm run,
candidate, dev request, or submission follows.

Artifact:

- `research/ARC2_TARGETED_SUPPORT_PANEL_RESULT_20261031.md`.
