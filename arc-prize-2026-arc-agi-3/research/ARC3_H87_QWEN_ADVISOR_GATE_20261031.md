# ARC3 H87 Qwen Advisor Gate Audit

- Artifacts: `27`
- Exact state matches: `21`
- Exact accepted matches: `13`
- Unmatched artifacts: `6`

## Accepted decisions

| Artifact | Game | Index | Level | Action | Margin | Evidence blocked | Followed |
|---:|---|---:|---:|---|---:|---|---|
| 1 | `tu93` | 22 | 2 | `UP` | 0.0000 | false | true |
| 3 | `sb26` | 32 | 2 | `SPACE` | 0.0000 | false | false |
| 5 | `sb26` | 33 | 2 | `SPACE` | 0.0000 | false | false |
| 6 | `sb26` | 34 | 2 | `SPACE` | 0.0000 | false | false |
| 7 | `sb26` | 35 | 2 | `SPACE` | 0.0000 | false | true |
| 8 | `sb26` | 39 | 2 | `SPACE` | 0.0000 | false | false |
| 9 | `sb26` | 40 | 2 | `SPACE` | 0.0000 | false | true |
| 10 | `sc25` | 26 | 1 | `RIGHT` | 0.3806 | false | false |
| 11 | `tu93` | 41 | 3 | `UP` | 0.3081 | false | true |
| 17 | `tu93` | 64 | 4 | `RIGHT` | 0.1327 | true | true |
| 21 | `tu93` | 107 | 5 | `LEFT` | 0.1568 | true | true |
| 24 | `tu93` | 140 | 6 | `UP` | 0.1185 | false | false |
| 26 | `tu93` | 146 | 6 | `RIGHT` | 0.0720 | false | false |

## Gate curve

| Margin | Kept mapped accepts | Followed next batch | tu93 | sb26 | sc25 |
|---:|---:|---:|---:|---:|---:|
| 0.000 | 11 | 4 | 4 | 6 | 1 |
| 0.025 | 10 | 3 | 3 | 6 | 1 |
| 0.050 | 10 | 3 | 3 | 6 | 1 |
| 0.100 | 9 | 3 | 2 | 6 | 1 |
| 0.150 | 8 | 3 | 1 | 6 | 1 |
| 0.200 | 8 | 3 | 1 | 6 | 1 |
| 0.300 | 8 | 3 | 1 | 6 | 1 |
| 0.400 | 6 | 2 | 0 | 6 | 0 |
| 0.500 | 6 | 2 | 0 | 6 | 0 |

The dangerous tu93 recommendations either had low first-token margin or proposed an action already observed to cause `game_over` in the same evidence window. Single-control games are treated as confidence-neutral because a margin cannot be computed from one candidate.
