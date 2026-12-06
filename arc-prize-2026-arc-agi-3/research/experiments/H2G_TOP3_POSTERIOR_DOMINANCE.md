# H2G: Posterior-Dominance Gate for Top3 UCB

Recorded:

- UTC: `2026-10-25T13:44:55Z`
- UTC+8: `2026-10-25T21:44:55+08:00`

## Motivation

The current UCB ranker has no observed top3 regression, but it changes several
gated candidate sets without adding hits. The verified 30-action memory-on
gain replaces `UP` with posterior mean `0.85` by `INTERACT` with posterior mean
`0.90`.

## Pre-registration

Keep the existing frequency-mass injection gate unchanged.

If UCB proposes additions and removals:

```text
if min(posterior_mean(added)) >= max(posterior_mean(removed)):
    emit UCB top3
else:
    emit frequency top3
```

The rule uses only evidence available before the candidate is emitted.

Keep only if every dataset/window slice retains its UCB top3 and effective-hit
count, the memory-on 30-action slice still has at least 11 hits, and at least
one slice has fewer set-changing injections.

Otherwise retain the current UCB ranker unchanged.

## Status

Completed. Rejected. The current success-UCB ranker remains unchanged.

## Result

The dominance gate:

- preserved the memory-on 30-action top3 count at `11`;
- reduced set-changing injections in four slices;
- kept every full-retained-history and 30-action result;
- but reduced the memory-on 15-action robustness slice from `11` to `10`
  top3 hits and effective hits.

The preregistered kill rule required no regression in every dataset/window
slice, so the treatment is rejected.

Audit:

- `research/ARC3_TOP3_SUCCESS_UCB_AUDIT.json`
- `research/ARC3_TOP3_SUCCESS_UCB_AUDIT.md`
