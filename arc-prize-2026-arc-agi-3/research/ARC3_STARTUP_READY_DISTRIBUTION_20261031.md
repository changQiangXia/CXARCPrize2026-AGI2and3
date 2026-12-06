# ARC3 startup-ready distribution

Recorded:

- UTC: `2026-10-31T08:08:00Z`
- UTC+8: `2026-10-31T16:08:00+08:00`

## Source

Local `remote_outputs/` kernel logs, parsed for:

- `READY after Ns`;
- `SERVER_HEALTH READY after Ns`;
- `DEADLINE at Ns`.

These observations span multiple ARC3 candidates but the same Kaggle RTX PRO
6000 serving family.

## Results

- ready observations: `34`;
- distinct ready-time values: `31`;
- minimum: `514s`;
- median: `1357s`;
- mean: `1372.8s`;
- maximum: `2479s`.

Threshold counts:

| Threshold | Ready observations above |
|---:|---:|
| 720s | 26 |
| 900s | 23 |
| 1200s | 19 |
| 1800s | 7 |
| 2400s | 2 |
| 3300s | 0 |

One log contains a real `DEADLINE at 720s` event:

`remote_outputs/candidate_duck_dprime_v2/arc3-duck-d-prime-candidate.log`

## Consequence

The original v83 `12 minute / 720 second` startup deadline is not safe for the
current observed serving environment. The source-identical v86 failure is
consistent with this measured long tail.

The startup-safe candidate uses `3300s` for both server startup and initial
HTTP retry grace. This:

- covers the observed `2479s` maximum;
- leaves approximately `821s` margin;
- avoids extending an unrecoverable job indefinitely.

This does not prove future cold-start reliability. It establishes that the
chosen threshold is grounded in the observed local run distribution.

Artifact:

- `research/ARC3_STARTUP_READY_DISTRIBUTION_20261031.json`
