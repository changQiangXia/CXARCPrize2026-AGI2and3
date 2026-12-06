# ARC3 Top3 Success-UCB Audit

Created: `2026-10-25T13:45:40.766765+00:00`

Observed public and memory-dev trajectory audit only. Matching the recorded next control is not model adoption, causal uplift, complete-game performance, or hidden-score evidence.

The existing frequency-mass gate is unchanged. Only the ordering of the emitted top-three candidate set changes.

## public_tufa

- Runs: `25`
- Games: `25`
- Transitions: `3720`

| Tail/level | Gated injections | Frequency hits | UCB hits | Delta | Effective delta | Dominance hits | Vs UCB | Changed UCB -> dominance | Paired W/L/T | Lower 95% |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| None | 6 | 5 | 5 | +0 | +0 | 5 | +0 | 5 -> 5 | 0/0/25 | +0.000 |
| 30 | 3 | 2 | 2 | +0 | +0 | 2 | +0 | 2 -> 1 | 0/0/25 | +0.000 |
| 15 | 1 | 1 | 1 | +0 | +0 | 1 | +0 | 1 -> 1 | 0/0/25 | +0.000 |

## memory_off_v1

- Runs: `10`
- Games: `10`
- Transitions: `1474`

| Tail/level | Gated injections | Frequency hits | UCB hits | Delta | Effective delta | Dominance hits | Vs UCB | Changed UCB -> dominance | Paired W/L/T | Lower 95% |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| None | 11 | 9 | 9 | +0 | +0 | 9 | +0 | 2 -> 1 | 0/0/10 | +0.000 |
| 30 | 12 | 8 | 8 | +0 | +0 | 8 | +0 | 4 -> 3 | 0/0/10 | +0.000 |
| 15 | 10 | 7 | 7 | +0 | +0 | 7 | +0 | 1 -> 1 | 0/0/10 | +0.000 |

## memory_on_v6

- Runs: `10`
- Games: `10`
- Transitions: `1500`

| Tail/level | Gated injections | Frequency hits | UCB hits | Delta | Effective delta | Dominance hits | Vs UCB | Changed UCB -> dominance | Paired W/L/T | Lower 95% |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| None | 12 | 9 | 9 | +0 | +0 | 9 | +0 | 2 -> 2 | 0/0/10 | +0.000 |
| 30 | 13 | 10 | 11 | +1 | +1 | 11 | +0 | 2 -> 2 | 1/0/9 | +0.000 |
| 15 | 12 | 9 | 11 | +2 | +2 | 10 | -1 | 3 -> 2 | 1/0/9 | +0.000 |

## Changed gated injections

| Dataset | Tail | Game | Level | First | Frequency top3 | UCB top3 | Freq hit | UCB hit |
|---|---:|---|---:|---|---|---|---:|---:|
| public_tufa | None | ar25 | 3 | LEFT | ['DOWN', 'LEFT', 'RIGHT'] | ['LEFT', 'RIGHT', 'UP'] | True | True |
| public_tufa | None | ka59 | 2 | UP | ['RIGHT', 'LEFT', 'UP'] | ['UP', 'DOWN', 'LEFT'] | True | True |
| public_tufa | None | re86 | 2 | DOWN | ['RIGHT', 'LEFT', 'UP'] | ['LEFT', 'UP', 'RIGHT'] | False | False |
| public_tufa | None | tu93 | 2 | UP | ['RIGHT', 'DOWN', 'UP'] | ['LEFT', 'INTERACT', 'UP'] | True | True |
| public_tufa | None | tu93 | 3 | UP | ['RIGHT', 'DOWN', 'UP'] | ['LEFT', 'UP', 'INTERACT'] | True | True |
| public_tufa | 30 | ar25 | 3 | LEFT | ['DOWN', 'LEFT', 'RIGHT'] | ['LEFT', 'RIGHT', 'UP'] | True | True |
| public_tufa | 30 | tu93 | 3 | UP | ['RIGHT', 'DOWN', 'UP'] | ['LEFT', 'UP', 'RIGHT'] | True | True |
| public_tufa | 15 | ar25 | 3 | LEFT | ['DOWN', 'LEFT', 'INTERACT'] | ['LEFT', 'INTERACT', 'DOWN'] | True | True |
| memory_off_v1 | None | ar25 | 3 | DOWN | ['DOWN', 'LEFT', 'INTERACT'] | ['LEFT', 'DOWN', 'RIGHT'] | True | True |
| memory_off_v1 | None | tu93 | 3 | UP | ['RIGHT', 'DOWN', 'UP'] | ['RIGHT', 'UP', 'LEFT'] | True | True |
| memory_off_v1 | 30 | ar25 | 3 | DOWN | ['DOWN', 'LEFT', 'INTERACT'] | ['LEFT', 'DOWN', 'RIGHT'] | True | True |
| memory_off_v1 | 30 | ar25 | 4 | DOWN | ['DOWN', 'LEFT', 'RIGHT'] | ['LEFT', 'RIGHT', 'DOWN'] | True | True |
| memory_off_v1 | 30 | ar25 | 5 | DOWN | ['DOWN', 'LEFT', 'RIGHT'] | ['LEFT', 'RIGHT', 'DOWN'] | True | True |
| memory_off_v1 | 30 | tu93 | 3 | UP | ['RIGHT', 'DOWN', 'UP'] | ['RIGHT', 'UP', 'LEFT'] | True | True |
| memory_off_v1 | 15 | tu93 | 4 | RIGHT | ['RIGHT', 'DOWN', 'LEFT'] | ['RIGHT', 'LEFT', 'UP'] | True | True |
| memory_on_v6 | None | ar25 | 3 | DOWN | ['DOWN', 'LEFT', 'INTERACT'] | ['LEFT', 'DOWN', 'INTERACT'] | True | True |
| memory_on_v6 | None | ar25 | 4 | INTERACT | ['DOWN', 'LEFT', 'UP'] | ['LEFT', 'RIGHT', 'DOWN'] | False | False |
| memory_on_v6 | 30 | ar25 | 3 | DOWN | ['DOWN', 'LEFT', 'INTERACT'] | ['LEFT', 'DOWN', 'INTERACT'] | True | True |
| memory_on_v6 | 30 | ar25 | 4 | INTERACT | ['DOWN', 'LEFT', 'UP'] | ['LEFT', 'DOWN', 'INTERACT'] | False | True |
| memory_on_v6 | 15 | ar25 | 3 | DOWN | ['DOWN', 'LEFT', 'INTERACT'] | ['LEFT', 'DOWN', 'INTERACT'] | True | True |
| memory_on_v6 | 15 | ar25 | 4 | INTERACT | ['DOWN', 'UP', 'LEFT'] | ['LEFT', 'DOWN', 'INTERACT'] | False | True |
| memory_on_v6 | 15 | ar25 | 5 | INTERACT | ['DOWN', 'UP', 'LEFT'] | ['LEFT', 'DOWN', 'INTERACT'] | False | True |

## Decision

No observed dataset/tail slice regresses in top3 or effective hits. The unchanged frequency-mass gate keeps injection eligibility and count identical to the control.
