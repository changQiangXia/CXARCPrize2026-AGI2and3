# ARC2 near-miss anatomy

Recorded:

- UTC: `2026-11-01T03:28:00Z`
- UTC+8: `2026-11-01T11:28:00+08:00`

Status: `diagnostic_only`

## Scope

We inspected the closest candidate in the frozen public-evaluation A+B pool for
the four outputs whose best candidate differed from truth by at most two
pixels.

| Output | Closest-candidate pixel difference | Main geometry |
| --- | ---: | --- |
| `28a6681f_0` | `2` | missing internal gradient pixels |
| `2b83f449_0` | `1` | one-cell endpoint/line priority |
| `7ed72f31_1` | `1` | vertical-vs-horizontal crossing |
| `8e5c0c38_0` | `2` | two missing cells inside a shaped region |
| `faa9f03d_0` | `2` | two vertical/horizontal crossings |

The table's exact nearest-candidate values come from post-prediction scoring;
the candidate pools themselves do not use test labels.

## What the errors have in common

The mistakes are local to intersections, boundaries, or one-cell gaps. Whole
object placement and output shape are already correct. The model often chooses
the horizontal line colour or background where the target continues a
vertical/diagonal colour.

This is materially different from a generic reranker failure: the exact grid
is absent from the selected pool, so a selector that only permutes existing
candidates cannot recover it. A useful next mechanism must generate or repair
one to two cells.

## Candidate mechanisms

1. A bounded lower-threshold DFS that reopens only the near-miss tasks and
   admits one additional path, with the current attempt 1 frozen.
2. A local line/region closure operator fitted to all demonstrations, applied
   only to a candidate whose demonstration reproduction is exact.
3. A model-rescoring mutation search over 1-2 cells, using the adapted model's
   augmented NLL and candidate disagreement mask.
4. A small classical residual classifier trained on synthetic one/two-cell
   corruptions, validated on task-disjoint demonstrations.

All four must be tested with a no-loss gate. A broad rule that changes many
pixels is rejected regardless of public score because the replacement
precision is too low.

## Current decision

No near-miss repair is merged yet. The existing candidate keeps its high
confidence top two. The bounded DFS reopen is the cheapest next screen because
it requires no new model and changes only candidate generation.
