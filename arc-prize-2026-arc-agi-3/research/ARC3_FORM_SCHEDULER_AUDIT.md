# ARC-AGI-3 Form-D1 Scheduler Audit

Created: `2026-10-25T06:31:45.451343+00:00`

E3 rate simulation with replicated public profiles and leave-one-game-out Kaplan-Meier completion proxy. Not hidden RHAE.

| Horizon | Policy | Started | Projected levels | P50 | P25 | Handovers | Min active |
|---:|---|---:|---:|---:|---:|---:|---:|
| 7200 | base_fresh | 96/110 | 85.30 | 101 | 102 | 86 | 0s |
| 7200 | form_fresh | 96/110 | 85.30 | 101 | 102 | 86 | 0s |
| 7200 | base_no_fresh | 97/110 | 84.60 | 96 | 103 | 87 | 0s |
| 7200 | form_no_fresh | 83/110 | 79.01 | 87 | 96 | 97 | 0s |
| 7200 | dprime | 88/110 | 82.57 | 93 | 98 | 91 | 0s |
| 21600 | base_fresh | 110/110 | 106.14 | 110 | 110 | 414 | 1113s |
| 21600 | form_fresh | 110/110 | 105.23 | 110 | 110 | 416 | 1318s |
| 21600 | base_no_fresh | 110/110 | 106.16 | 110 | 110 | 414 | 1113s |
| 21600 | form_no_fresh | 110/110 | 105.23 | 110 | 110 | 416 | 1318s |
| 21600 | dprime | 110/110 | 105.56 | 110 | 110 | 417 | 1336s |
| 32400 | base_fresh | 110/110 | 107.12 | 110 | 110 | 677 | 1611s |
| 32400 | form_fresh | 110/110 | 107.20 | 110 | 110 | 681 | 1993s |
| 32400 | base_no_fresh | 110/110 | 107.12 | 110 | 110 | 677 | 1606s |
| 32400 | form_no_fresh | 110/110 | 107.20 | 110 | 110 | 681 | 1993s |
| 32400 | dprime | 110/110 | 106.95 | 110 | 110 | 664 | 1601s |

## Decision

Terminal Form-D1 delta versus matched fresh-first base: `+0.08` projected levels.

Decision: `reject_no_terminal_increment`.
