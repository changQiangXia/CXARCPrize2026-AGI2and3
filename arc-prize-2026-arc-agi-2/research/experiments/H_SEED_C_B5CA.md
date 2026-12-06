# Experiment Card: H_SEED_C_B5CA

> **Policy status:** this completed experiment fine-tuned from an existing
> pretrained checkpoint using per-task LoRA TTT, which is allowed. Any rerun
> must remain serial and be recorded in the experiment ledger.

- Date: 2026-10-21 to 2026-10-22 UTC
- H0: A third independent TTT pass does not move the generated correct grid
  for `b5ca7ac4_0` into its top two.
- H1: A third independent pass moves the correct grid into its top two and a
  best-pass selector recovers the output.
- Primary metric: exact top-2 hit for this output. MDE is one output,
  `1 / 120 = 0.833` points on the full evaluation scale.
- Change: keep primary seeds A unchanged; run one additional tail pass with
  train=31, LoRA=211, eval=47.
- Control: A seeds plus the previously tested B seeds (17/137/29).
- Budget: at most 1.0 local GPU-hour.
- Kill: no correct grid in the A or C passes, or the correct grid remains
  outside the selected top two.

## Results

- A pass: 533.3 seconds; correct grid generated at rank 4.
- C pass: 440.4 seconds; correct grid generated at rank 2.
- Previously tested B pass: 526.7 seconds; correct grid at rank 3.
- Selecting the whole calibrated top-2 from the stronger pass recovers the
  correct grid. A+C replay scores `1.0` task unit for this output.
- The experiment therefore confirms generation variance: two seeds generated
  the answer but no tested selection formula could recover it; a third seed
  brought it into a selectable position.

## Decision

- Retain the conclusion that generation variance can hide an answer already
  produced by stochastic decoding.
- Use the result to justify candidate verification and selection without
  cross-pass support amplification.
- Any additional TTT pass must have a preregistered serial budget and expected
  gain.
