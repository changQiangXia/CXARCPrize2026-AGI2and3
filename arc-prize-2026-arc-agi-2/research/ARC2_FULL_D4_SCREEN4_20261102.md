# ARC2 full-data D4 adapter four-task screen

Recorded:

- UTC: `2026-11-01T19:51:31Z`
- UTC+8: `2026-11-02T03:51:31+08:00`

Status: `screen_pass_but_not_independent_of_previous_adapter_gain`

## Arm

Adapter:

`/root/arc2_artifacts/models/arc2_nabidnur_full_d4_steps2000_rank256`

- 1,000 public training tasks;
- 8,000 D4/colour rows;
- 2,000 steps;
- adapter SHA-256:
  `764d99e99eff1d22b5a800297a6f802bdce15e7df9ff8891a048fcc06d11f90a`;
- training loss: `0.0495381`;
- peak training memory: `12,142 MiB`;
- training elapsed: `1,057.6s`.

## Matched result

Four fixed public-evaluation tasks:

```text
8f3a5a89  31f7f899  332f06d7  800d221b
```

The control selected zero outputs correctly on this difficult subset.

The full adapter plus ordinary A/B TTT:

- completed `4/4` tasks;
- had no timeouts;
- kept `attempt_1` unchanged;
- preserved zero known losses;
- selected one new exact output: `8f3a5a89_0`;
- four-task screen score: `0.0 -> 25.0`.

Artifact:

`research/ARC2_FULL_D4_SCREEN4_20261102.json`

## Candidate-pool diagnosis

| Task | Control selected | Control pool exact rank | Adapter pool exact rank |
| --- | --- | ---: | ---: |
| `8f3a5a89_0` | no | absent | `2` |
| `31f7f899_0` | no | absent | `5` after A+B |
| `332f06d7_0` | no | absent | absent |
| `800d221b_0` | no | `4` | `3` after A+B |

The `8f3a5a89` gain exactly repeats a known gain from the earlier 760-task
holdout adapter, so it is not yet independent evidence for the full-data
adapter.

`800d221b` is informative: the truth exists in both the base and adapter
pools, but neither is selected. The candidate is:

- base A rank `3`;
- base B rank `2`;
- adapter A+B rank `3`;
- 28/900 cells differ from the selected base top-1 (Hamming `0.0311`).

This supports a conservative three-source selector hypothesis only after it is
checked on non-screen panels. A rank-3 rule without the near-miss gate loses
`d8e07eb2_0` on the independent public-16 adapter panel and is rejected.

## Decision

Keep the full adapter as a frontier candidate mechanism, but do not call the
four-task result a new independent gain. Before integration:

1. evaluate the remaining 12 tasks from the frozen public-16 panel;
2. require a gain outside the previously observed adapter gains;
3. require zero exact losses;
4. keep `attempt_1` frozen and change only `attempt_2`;
5. do not integrate a broad rank-3 selector.
