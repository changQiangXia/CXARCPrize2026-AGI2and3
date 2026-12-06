# ARC3 stuck-state novel-action ranker

Recorded: `2026-10-31T07:53:07.203467+00:00`

## Protocol

- event files: `231`
- unique action rows: `3512`
- unique states: `944`
- games: `14`
- features: `1439`
- folds: `5` game-disjoint

## Results

| Arm | Safe effective | Safe novel | Game over | Route match |
|---|---:|---:|---:|---:|
| learned | 0.9460 | 0.6441 | 0.0032 | 0.1000 |
| least recent | 0.9460 | 0.5657 | 0.0064 | 0.0923 |

Paired safe-novel W/T/L: `165/688/91`.

Decision: `reject_stuck_novel_ranker`.

Public exact-engine counterfactual labels and game-disjoint CV. Novel visible state is not complete-game route progress; no hidden score or dev authorization is implied.

