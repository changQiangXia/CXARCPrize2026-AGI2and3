# Dev request: ARC2 NVARC Astra/rule non-LOO fallback

Recorded:

- UTC: `2026-11-02T01:27:00Z`
- UTC+8: `2026-11-02T09:27:00+08:00`

Status: `awaiting_user_approval`

## Candidate

Kernel:

`intoxicatinglips/arc2-nvarc-astra-rule`

Path:

`kaggle_kernels/candidate_arc2_nvarc_astra_rule/`

- notebook: `257,356` bytes;
- notebook SHA-256:
  `c5127ce22e14d1dcd8b013452b12a83510a294c2e6f746956598dea3c953fa34`;
- metadata SHA-256:
  `513e96428c7beb5c9c61f312cfe369c30d0b4ad02d4bdc70479ef79076196031`;
- manifest SHA-256:
  `b8e829f2f1165eaaace0ed133ba7d2ed1eeaa693453faf63ba833fc075266c59`.

This is the non-LOO fallback after the staged confirmation regression. It
contains the source-bound NVARC adaptive base, Astra/D4, structural V23 and
exact-rule union overlays. Staging is explicitly disabled.

## Local gates

- source-bound 8-task control: `62.5`;
- b6 regression probe with no-LOO candidate: `b6f77b65_0/_1/_2` all
  selected, truth ranks `2/1/2`;
- full 120-task frozen NVARC-A CPU replay: base `26.9444`, Astra/V23
  `29.4444`, exact rules unchanged;
- Astra/V23: 3 attempt-2 promotions, 0 attempt-1 changes;
- rule union: 0 public-evaluation activations;
- static validator: all checks pass;
- full regression: `228 passed`.

## Requested dev

One `NvidiaL4` dev run of the exact candidate, focused on:

- `31f7f899_0`;
- `800d221b_0`;
- `eee78d87_0`;
- if present in the dev output, `b6f77b65_0` and `b6f77b65_2` as
  preservation checks.

Do not submit scoring without separate approval. No remote action has been
performed.
