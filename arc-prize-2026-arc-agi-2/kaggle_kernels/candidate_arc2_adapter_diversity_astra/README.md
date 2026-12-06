# ARC2 Adapter Diversity Astra

Private candidate over the verified `31.94` Woguoat control.

Execution:

1. main A pass from the base checkpoint;
2. established base-seed B tail for ordinary low-confidence tasks;
3. global-adapter C tail for confident-but-contested tasks;
4. freeze the base A+B attempt-1 selection;
5. use a novel adapter C grid for attempt-2 only when base top-1 appears in at
   least 75% of its views and the adapter grid is absent from the full base
   pool;
6. run the existing Astra expert last, attempt-2 only and fail-open.

The adapter is uploaded through a lossless gzip to reduce transfer size. Kaggle
exposes the expanded 1,057,197,744-byte safetensors file after processing; the
solver accepts either form and verifies the same 506-tensor schema before use.

Evidence:

- eight-task pilot: `22.9167 -> 35.4167`, one gain, zero loss;
- independent 16-task confirmation: `31.25 -> 37.50`, gain
  `8f3a5a89_0`, zero loss, one changed output;
- confirmation report:
  `research/ARC2_ADAPTER_CONFIDENT_NOVELTY_EVAL16_20261101.json`;
- dev panel is configured as `31f7f899,8f3a5a89,6e453dd6` so the C-pass
  diversity, gain, and base-solution preservation are exercised;
- full regression: `142 passed`;
- static candidate validator passes.

Remote authorization remains closed. No kernel push, dev run, or scoring
submission is implied by this file.
