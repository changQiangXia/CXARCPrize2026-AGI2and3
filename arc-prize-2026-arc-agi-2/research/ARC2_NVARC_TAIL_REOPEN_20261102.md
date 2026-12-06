# ARC2 NVARC tail-reopen rejection

Recorded:

- UTC: `2026-11-02T01:15:39Z`
- UTC+8: `2026-11-02T09:15:39+08:00`

Status: `kill`

## Hypothesis

The source-bound NVARC staged candidate's Pacer treated `31f7f899` as settled
because its top candidate had high support, even though the output had ten
different candidate grids. A more conservative scheduler should require all
of:

```text
c1 >= max(6, views/2)
c1 >= 3*c2 + 2
n_unique <= 3
```

before marking an output settled.

## Candidate

`kaggle_kernels/candidate_arc2_nvarc_staged_loo_tail_reopen/`

Kernel:

`intoxicatinglips/arc2-nvarc-staged-loo-tail-reopen`

- notebook: `989,134` bytes;
- notebook SHA-256:
  `8de5b864f4a8778cedd9f29c9641446e06a90c8fd114b1fa6320b734ae567ab1`;
- metadata SHA-256:
  `e12dd7edb9e7bc49476296e729940c8815b681cf6d77a860d01d051298cd139a`;
- manifest SHA-256:
  `23744303053b49c45c30a8cd0765d0772a6714e6f3f2ea41e5e2e82cbd8f0f1f`;
- static validator passed;
- source-bound staged LOO, stable seed and exact-rule union retained.

## Matched panel result

The tail-enabled run scheduled B tails for all four tasks:

| Run | Score / 100 | Selected exact outputs |
| --- | ---: | --- |
| control | `25` | `eee78d87_0` |
| source-bound staged, original Pacer | `75` | `8f3a5a89_0`, `800d221b_0`, `eee78d87_0` |
| tail-reopen | `50` | `8f3a5a89_0`, `eee78d87_0` |

Tail-reopen diagnostics:

- `31f7f899_0`: truth absent from both A and B candidate pools;
- `800d221b_0`: truth present in the raw A+B pool at rank `3`, outside top
  two;
- `8f3a5a89_0`: exact at rank `2`;
- `eee78d87_0`: exact at rank `1`.

The extra B pass did not recover `31f7f899` and displaced the selected
`800d221b` candidate. Decision: kill tail-reopen; retain the original
source-bound rule-union candidate.

No Kaggle push, dev, scoring or upload was performed.
