# Experiment Card: H2B_STAGNATION_BATCH

- Date: 2026-10-22 UTC
- H0: A stagnation batch cap does not improve RHAE or level completion.
- H1: After sustained no-level progress from level 2 onward, executing one
  action and forcing a new observation avoids a stale multi-action tail.
- Primary metric: RHAE on the `wa30` public game.
- MDE: `+1.0` mean RHAE.
- Change: `ARC3_STAGNATION_BATCH_LIMIT=1`, soft threshold 120 actions or
  80,000 generated tokens, hard threshold 180 actions or 160,000 tokens.
- Control: the public four-pass `wa30` audit, mean RHAE `3.215`, with the same
  single-run development configuration.
- Cost budget: 1.2 remote GPU-hours, including model startup.
- Kill: the guard never fires, completed levels decrease, or RHAE falls below
  the matched baseline.

## Offline evidence

Across 67 incomplete final-level tails in the public 100-trajectory artifact:

- action count separates incomplete tails from completed levels with AUC
  `0.820`;
- human-relative action ratios have AUC only `0.531`;
- the original 240-action threshold fires on zero tails;
- threshold 120 fires on 14 tails, 8 of which another replicate completed;
- only 9/417 completed levels (2.2%) reach 120 actions.

On the private v3 `ft09` trace:

- two real actions left the interior board unchanged;
- the original cycle rule falsely flagged the useful retry batches at actions
  5 and 9 by treating a one-step no-op as period 1;
- excluding period 1 removes both false positives.

## Results

- Private v4 patch applied and imported cleanly.
- Server reached ready in 514 seconds.
- `wa30` ran for 1,200 seconds: RHAE `2.22`, 1/9 levels, 245 actions,
  143,853 generated tokens.
- Level 2 consumed 188 actions after level 1 completed.
- Every one of the 245 calls used `batch_size=1`; there was no multi-action
  batch for the limiter to shorten.
- The model already tried LEFT, RIGHT, UP, DOWN, SPACE, and RESET extensively.
- No stagnation guard message appeared in the trace because the activation
  condition was never met.
- The v4 score equals one public `wa30` replicate (`2.22`) but is below the
  four-pass mean (`3.215`); one run cannot establish a stable regression.

## Decision

- Kill the batch-shortening version of H2: it is inert on the observed failure.
- Keep the patch and tests as opt-in experimental infrastructure.
- Set `ARC3_STAGNATION_BATCH_LIMIT=0` in the local candidate default.
- The next useful intervention must change reasoning/re-grounding or move compute
  away from a single-step stagnation, not merely cap a batch that is already
  one action long.
