# ARC-AGI-3 State Alignment Audit

Created: `2026-10-25T09:41:10.448861+00:00`

Exact replay of public first-level action prefixes through the official public game engines. The audit validates the binary level-1 outcome, describes success/failure divergence, and counts exact visible-state action support. It is not a model intervention and does not estimate hidden score.

## Replay validation

- Games: `25`
- Replay errors: `0`
- Games with both level-1 success and failure: `20`
- Success-only games: `['lp85', 'sb26', 'su15']`
- Failure-only games: `['tr87', 'wa30']`

## First divergence

- Matched success/failure pairs: `1176`
- Divergence pairs: `1176`
- Diverged within 2 actions: `987`
- Diverged within 8 actions: `1156` (98.3%)
- Game-cluster lower bound for within-8 rate: `97.5%`
- Failure later tried winning action type: `1173` / `1176` (99.7%)
- Game-cluster lower bound: `99.5%`

| Game | Success | Fail | Pairs | Median shared actions | Within 8 | Same action type | Failure later type |
|---|---:|---:|---:|---:|---:|---:|---:|
| `ar25` | 15 | 5 | 75 | 0 | 100.0% | 0/75 | 74/75 |
| `bp35` | 18 | 2 | 36 | 0.5 | 97.2% | 7/36 | 36/36 |
| `cd82` | 5 | 15 | 75 | 0 | 100.0% | 5/75 | 75/75 |
| `cn04` | 3 | 17 | 51 | 1 | 98.0% | 0/51 | 51/51 |
| `dc22` | 2 | 18 | 36 | 0.0 | 100.0% | 9/36 | 36/36 |
| `ft09` | 15 | 5 | 75 | 1 | 94.7% | 75/75 | 75/75 |
| `g50t` | 1 | 19 | 19 | 2 | 100.0% | 0/19 | 19/19 |
| `ka59` | 11 | 9 | 99 | 2 | 96.0% | 0/99 | 99/99 |
| `lf52` | 15 | 5 | 75 | 1 | 98.7% | 13/75 | 73/75 |
| `ls20` | 4 | 16 | 64 | 0.0 | 100.0% | 0/64 | 64/64 |
| `m0r0` | 1 | 19 | 19 | 0 | 94.7% | 0/19 | 19/19 |
| `r11l` | 18 | 2 | 36 | 0.0 | 100.0% | 36/36 | 36/36 |
| `re86` | 13 | 7 | 91 | 1 | 100.0% | 0/91 | 91/91 |
| `s5i5` | 6 | 14 | 84 | 2.0 | 95.2% | 84/84 | 84/84 |
| `sc25` | 2 | 18 | 36 | 2.0 | 100.0% | 20/36 | 36/36 |
| `sk48` | 2 | 18 | 36 | 2.0 | 100.0% | 0/36 | 36/36 |
| `sp80` | 13 | 7 | 91 | 0 | 97.8% | 0/91 | 91/91 |
| `tn36` | 13 | 7 | 91 | 0 | 100.0% | 91/91 | 91/91 |
| `tu93` | 17 | 3 | 51 | 0 | 96.1% | 0/51 | 51/51 |
| `vc33` | 18 | 2 | 36 | 2.0 | 100.0% | 36/36 | 36/36 |

## Exact state support

At each divergence state, action support was counted across successful traces for the same game.

- Unique divergence states: `98`
- Macro share with a unanimous winner action: `10.3%`
- Macro share where the failure action was also observed as a winning action at that exact state: `63.8%`

## State plus action context

The same state was re-keyed with the previous 0–4 exact actions.

| Context actions | Repeat contexts | Repeat-context unanimity | Pair unanimity | Failure action also winning |
|---:|---:|---:|---:|---:|
| 0 | 1059 | 20.3% | 7.4% | 75.8% |
| 1 | 1163 | 33.8% | 20.9% | 50.7% |
| 2 | 1110 | 37.0% | 34.2% | 45.2% |
| 3 | 993 | 38.3% | 37.6% | 43.5% |
| 4 | 906 | 41.0% | 38.9% | 43.0% |

- Strict state-only preference pairs: `68`
- Strict state-plus-4-action preference pairs: `104` across `10` games

## Decision

Most matched success/failure trajectories diverge within the first few actions. Failure trajectories almost always try the winning action type later, so action-type repetition alone is not a useful trigger and action 8 is not the first observable decision boundary. The current matched dev arm may test fork as implemented, but no additional early forks or action-type heuristics should be stacked. Adding the previous four exact actions raises pair-level winner unanimity only to 38.9% and leaves the failure action also winning in 43.0% of pairs. Context helps but remains too fragmented and ambiguous for a public-state dictionary promotion. Only 104 strict state-plus-four-action preference pairs survive, and they cover 10 games with three games contributing most examples. Do not start preference fine-tuning from this set; it can serve only as a diagnostic slice until substantially broader game-disjoint data is available.

Action 8 remains only a matched-arm hypothesis. This audit does not justify adding another fork, a generic action-type repeat rule, or a game-specific public-state lookup.
