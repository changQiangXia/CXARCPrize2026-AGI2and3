# Experiment Card: H_GATED_POOL_A6F

> **Policy status:** this completed experiment fine-tuned from an existing
> pretrained checkpoint using per-task LoRA TTT, which is allowed. Any rerun
> must remain serial and be recorded in the experiment ledger.

- Date: 2026-10-21 UTC
- H0: A second independent TTT pass gated at the median kgmon confidence
  does not recover `a6f40cea_0`.
- H1: The gated second pass recovers `a6f40cea_0` while preserving every
  baseline candidate.
- Primary metric: top-2 exact-match score on this output, reported against
  the 120-task metric scale. MDE is one output, `1 / 120 = 0.833` points.
- Change: run the existing adaptive candidate with one worker and 60 minutes.
  Compare pass A selection with pass-A/pass-B median-confidence gated pooling.
- Control: existing `score_kgmon` on the first TTT pass only.
- Folds / seeds: public evaluation output `a6f40cea_0`; pass seeds are the
  candidate defaults A=(1,42,2) and B=(17,137,29).
- Cost budget: at most 1.0 local GPU-hour.
- Kill: no correct grid in either pass, gated pooling loses a baseline
  candidate, or the run times out before an independent B pass.

## Pre-run evidence

- Two public candidate archives independently generated the correct grid for
  `a6f40cea_0`, but neither seed selected it in the top two.
- Median-confidence gated pooling recovered this output on the public audit.
- A paired task bootstrap over 120 evaluation tasks estimated `+2.08` points
  with a 95% interval of `[0.00, 5.00]`, so the effect is promising but not
  statistically decisive.

## Results

- Pass A: 209.7 seconds, 128 training steps, loss `0.01824`.
- Pass B: 178.7 seconds, 128 training steps, loss `0.01846`.
- Pass A generated the correct grid and selected it as attempt 2.
- Naive pooled `score_kgmon` moved the A-only truth from attempt 2 to rank 3
  because two wrong grids were reproduced by both passes and gained support.
- Selection score over all currently available local evaluation outputs:
  - Pass A only: `4.5` task units.
  - Naive A+B pooled kgmon: `4.0` task units.
  - Median-gated union of each pass's own top two: `5.0` task units.
- The local run therefore rejects the ordinary pooled-kgmon policy and supports
  a per-pass evidence union on low-confidence outputs.

## Decision

- Revert the original "median gate then re-rank the full pooled pool" idea.
- Preserve the per-pass top-2 union as selection evidence.
- Any additional TTT task must be preregistered with a serial compute budget
  and explicit expected gain.
- Unit tests and the local 9-output replay pass.
