# ARC3 relational goal-transfer audit

Recorded: `2026-10-31T07:11:52.060286+00:00`

## Protocol

- rows: `5502`
- games: `25`
- condition: at least two prior level boundaries and eleven negatives
- train and select predicate using prior levels of the same game only
- evaluate the untouched next level
- no game id, actions, future frame, or hidden data in a predicate

## Results

| Feature family | Features | Eligible | Candidate targets | Candidates | Exact transfer | Any exact target | Games with success |
|---|---:|---:|---:|---:|---:|---:|---:|
| `static` | 35 | 128 | 11 | 69 | 0.9275 | 10 | 2 |
| `relational` | 1428 | 128 | 35 | 993 | 0.3353 | 25 | 7 |
| `combined` | 1463 | 128 | 35 | 1062 | 0.3738 | 25 | 7 |

Decision: `reject_relational_goal_transfer`.

Exact public-route transfer audit. It measures whether generic observable threshold predicates remain exact on the next level; it is not a complete goal policy, hidden-game result, or score estimate.

