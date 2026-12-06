# ARC2 source-bound staged confirm8 regression

Recorded:

- UTC: `2026-11-02T01:24:00Z`
- UTC+8: `2026-11-02T09:24:00+08:00`

Status: `kill_staged_loo_as_finalist`

## Run

Candidate source:

`kaggle_kernels/candidate_arc2_nvarc_staged_loo_astra_rule/`

The run used the 8-task / 14-output confirmation panel:

```text
1818057f  3a25b0d8  4c416de3  7b80bb43
b0039139  b6f77b65  bf45cf4b  d35bdbdc
```

The run was A-only, with Pacer tails disabled, so the result isolates the
source-bound staged LOO candidate pool.

## Result

| Arm | Score / 100 | Solved outputs |
| --- | ---: | ---: |
| frozen control | `62.5` | `8/14` |
| staged candidate | `58.3333` | `7/14` |

The staged candidate lost:

- `b6f77b65_0`: truth rank `3`;
- `b6f77b65_2`: truth rank `3`.

The candidate preserved the other solved outputs, but two output losses on a
single multi-output task are unacceptable for a scoring finalist. The
candidate's four-task gain/preservation screen is not sufficient evidence of
non-regression.

## Decision

Kill staged LOO as the current finalist candidate. The compact Astra/rule
overlays remain independently useful, but must sit on a source-bound
**non-LOO** base unless a pre-LOO guard or a larger task-disjoint confirmation
proves otherwise.

No Kaggle action was performed.
