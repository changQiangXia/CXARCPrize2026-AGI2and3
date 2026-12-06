# ARC3 shallow goal-tree transfer

Recorded: `2026-10-31T07:20:08.344526+00:00`

## Protocol

- rows: `5502`
- games: `25`
- train one tree per target using earlier levels of the same game
- require two prior boundaries and eleven negatives
- target next level is completely untouched
- promotion gate is recorded in the JSON before comparison

## Results

| Family | Depth | Train-exact | Mean target AUC | AUC>=.75 | Boundary top1 | Exact target | Games AUC>=.75 |
|---|---:|---:|---:|---:|---:|---:|---:|
| `static` | 1 | 11/128 | 0.9539 | 10 | 9 | 9 | 2 |
| `static` | 2 | 20/128 | 0.7949 | 12 | 10 | 10 | 3 |
| `static` | 3 | 35/128 | 0.7307 | 17 | 10 | 10 | 5 |
| `static` | 4 | 48/128 | 0.7104 | 22 | 11 | 11 | 5 |
| `relational` | 1 | 35/128 | 0.7734 | 20 | 17 | 17 | 8 |
| `relational` | 2 | 64/128 | 0.7360 | 32 | 21 | 21 | 10 |
| `relational` | 3 | 101/128 | 0.7050 | 45 | 27 | 27 | 9 |
| `relational` | 4 | 110/128 | 0.6995 | 49 | 28 | 28 | 9 |
| `combined` | 1 | 35/128 | 0.7618 | 20 | 17 | 17 | 8 |
| `combined` | 2 | 65/128 | 0.7285 | 33 | 21 | 21 | 11 |
| `combined` | 3 | 97/128 | 0.7143 | 46 | 28 | 28 | 10 |
| `combined` | 4 | 109/128 | 0.7057 | 50 | 29 | 29 | 11 |

Decision: `reject_shallow_goal_tree_transfer`.

Public-route cross-level audit only. A goal-boundary probability is not a complete goal policy, route-safety guarantee, hidden score, or dev-ready mechanism.

