# ARC3 Beta-Bernoulli Phase Guard Audit

Created: `2026-10-25T12:28:44.536394+00:00`

Public and memory-dev trajectory audit only. Potential actions saved are not accepted live actions or hidden RHAE.

## public_tufa

- Games: `25`
- Transitions: `3720`

| Minimum support | Groups | Potential actions | Games with support | Later-success conflicts |
|---:|---:|---:|---:|---:|
| 1 | 910 | 303 | 24 | 0 |
| 2 | 62 | 241 | 17 | 0 |
| 3 | 30 | 211 | 13 | 0 |

## memory_off_v1

- Games: `10`
- Transitions: `1474`

| Minimum support | Groups | Potential actions | Games with support | Later-success conflicts |
|---:|---:|---:|---:|---:|
| 1 | 52 | 0 | 7 | 0 |
| 2 | 0 | 0 | 0 | 0 |
| 3 | 0 | 0 | 0 | 0 |

## memory_on_v6

- Games: `10`
- Transitions: `1500`

| Minimum support | Groups | Potential actions | Games with support | Later-success conflicts |
|---:|---:|---:|---:|---:|
| 1 | 44 | 1 | 8 | 0 |
| 2 | 1 | 0 | 1 | 0 |
| 3 | 0 | 0 | 0 | 0 |

## Decision

Safe-profile minimum support: `2`.

Requiring two failures retains most audited public opportunities while eliminating single-observation blocks. The current memory-dev traces produce no eligible block at support two.
