# ARC-AGI-3 Coverage Scheduler Audit

Created: `2026-10-24T20:40:13.411237+00:00`

The 15 measured run profiles are replicated to 110 games. Public Kaplan-Meier completion curves are a scheduling proxy, not hidden RHAE. The implemented priority floor is a softer approximation of the simulated hard slices and still requires matched A/B.

| Horizon | Policy | Started | Min active | Projected levels | P50 coverage |
|---:|---|---:|---:|---:|---:|
| 7200 | fcfs | 96/110 | 0s | 85.30 | 101 |
| 7200 | base_priority | 97/110 | 0s | 84.60 | 96 |
| 7200 | level1_floor | 97/110 | 0s | 84.49 | 96 |
| 7200 | coverage_fcfs_300 | 110/110 | 548s | 88.03 | 101 |
| 7200 | coverage_fcfs_600 | 110/110 | 548s | 88.10 | 101 |
| 7200 | coverage_dprime_300 | 110/110 | 300s | 83.62 | 91 |
| 7200 | coverage_dprime_600 | 110/110 | 548s | 88.03 | 99 |
| 21600 | fcfs | 110/110 | 1176s | 104.91 | 110 |
| 21600 | base_priority | 110/110 | 1113s | 106.16 | 110 |
| 21600 | level1_floor | 110/110 | 1113s | 106.14 | 110 |
| 21600 | coverage_fcfs_300 | 110/110 | 1618s | 105.40 | 110 |
| 21600 | coverage_fcfs_600 | 110/110 | 1318s | 105.13 | 110 |
| 21600 | coverage_dprime_300 | 110/110 | 1293s | 105.34 | 110 |
| 21600 | coverage_dprime_600 | 110/110 | 1336s | 105.56 | 110 |
| 32400 | fcfs | 110/110 | 1990s | 107.38 | 110 |
| 32400 | base_priority | 110/110 | 1606s | 107.12 | 110 |
| 32400 | level1_floor | 110/110 | 1610s | 107.12 | 110 |
| 32400 | coverage_fcfs_300 | 110/110 | 2331s | 107.36 | 110 |
| 32400 | coverage_fcfs_600 | 110/110 | 2279s | 107.31 | 110 |
| 32400 | coverage_dprime_300 | 110/110 | 1797s | 106.89 | 110 |
| 32400 | coverage_dprime_600 | 110/110 | 1757s | 106.95 | 110 |

## Decision

Coverage-first slices protect early game admission and improve the short-horizon completion proxy, but the advantage is approximately neutral by the full 9-hour horizon. The exact base-priority simulation includes a separate `level1_floor` arm that mirrors the candidate's switchable floor. Do not claim a terminal score gain without matched remote A/B.


## Exact level-1 floor sensitivity

| Horizon | Floor | Started | Projected levels | Min active |
|---:|---:|---:|---:|---:|
| 7200 | 250 | 97/110 | 84.49 | 0s |
| 7200 | 500 | 97/110 | 84.72 | 0s |
| 7200 | 750 | 95/110 | 84.71 | 0s |
| 7200 | 1000 | 97/110 | 83.41 | 0s |
| 7200 | 1500 | 96/110 | 85.30 | 0s |
| 7200 | 2500 | 96/110 | 85.30 | 0s |
| 7200 | 5000 | 96/110 | 85.30 | 0s |
| 21600 | 250 | 110/110 | 106.14 | 1113s |
| 21600 | 500 | 110/110 | 106.19 | 1113s |
| 21600 | 750 | 110/110 | 106.14 | 1113s |
| 21600 | 1000 | 110/110 | 106.21 | 1113s |
| 21600 | 1500 | 110/110 | 106.16 | 1113s |
| 21600 | 2500 | 110/110 | 106.16 | 1113s |
| 21600 | 5000 | 110/110 | 106.16 | 1113s |
| 32400 | 250 | 110/110 | 107.12 | 1610s |
| 32400 | 500 | 110/110 | 107.12 | 1609s |
| 32400 | 750 | 110/110 | 107.12 | 1612s |
| 32400 | 1000 | 110/110 | 107.12 | 1616s |
| 32400 | 1500 | 110/110 | 107.12 | 1619s |
| 32400 | 2500 | 110/110 | 107.12 | 1619s |
| 32400 | 5000 | 110/110 | 107.12 | 1619s |