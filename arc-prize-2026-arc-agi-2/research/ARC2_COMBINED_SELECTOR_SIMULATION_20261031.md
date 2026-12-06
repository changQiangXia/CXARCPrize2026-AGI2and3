# ARC2 combined selector simulation

Recorded: `2026-10-31T20:26:00Z`

Status: `invalidated_by_failed_extra_view_seed_replication`

## What is combined

1. exact public A/B candidate control;
2. only `.x` extra-view candidates from the failure panel;
3. zero-parameter KGMon/augmentation-NLL top-2 consensus;
4. existing Astra expert on `0934a4d8_0`;
5. control attempt 1 is always preserved.

The simulation deliberately does **not** replace the base pool with the extra
run: doing that incorrectly credited seed variation as a treatment gain.

## Public evaluation

| Arm | Score | Delta | Gains | Losses |
|---|---:|---:|---|---|
| exact control | 27.361 | 0.000 | - | - |
| metric + extra candidates | 29.861 | **+2.500** | 4 | 0 |
| metric + extra + Astra | **30.694** | **+3.333** | 5 | 0 |

Final gains:

```text
0934a4d8_0
4c7dc4dd_0
800d221b_0
8e5c0c38_0
b5ca7ac4_0
```

Task bootstrap for the final simulation:

```text
[+0.833, +6.667]
```

Changing the entire extra failed-pool run to the final candidate would alter
46 outputs before Astra. The churn remains a material hidden-risk concern.

## Claim boundary

This is a CPU simulation over observed candidates, not an end-to-end 120-task
TTT run. The extra-view run had five budget timeouts and used the forced-all
branch. The final kernel must use a strict confidence gate and cannot claim
the simulated score until a matching run exists.

The metric selector and Astra gains are evaluation-only; provided-test
coverage does not establish private-rerun gain.

## Decision

The second seed triggered extra views with no timeout but did not generate
`8e5c0c38_0`. The matched gain therefore failed replication and the
`30.694` combined score must not be treated as the candidate's expected score.

- reject the gated-extra branch;
- do not push the built gated candidate to dev;
- keep only the separately audited metric-consensus and Astra components as
  research evidence;
- return to a different generator or verifier direction before another dev
  request.

## Evidence

- simulation:
  `research/ARC2_COMBINED_SELECTOR_SIMULATION_20261031.json`;
- implementation:
  `src/simulate_arc2_combined_candidate.py`;
- metric selector:
  `research/ARC2_METRIC_CONSENSUS_20261031.md`;
- extra-view panel:
  `research/ARC2_EXTRA_VIEW_FAILURE_PANEL_20261031.md`.
