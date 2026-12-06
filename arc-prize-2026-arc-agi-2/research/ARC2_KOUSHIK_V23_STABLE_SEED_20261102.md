# ARC2 Koushik V23 stable-seed challenger

Recorded:

- UTC: `2026-11-02T01:31:00Z`
- UTC+8: `2026-11-02T09:31:00+08:00`

Status: `high_score_challenger_not_remote_tested`

## What changed

Control:

`kaggle_kernels/candidate_arc2_koushik_v1_astra_structural_v23/`

The only treatment in this candidate is:

```text
aug_dataset.augment(seed=hash(bk) % 1024**2)
        ->
aug_dataset.augment(seed=stable_seed(bk))
```

`stable_seed` is CRC32 with a fixed modulus. It does not change the model,
TTT, Astra, structural V23 expert logic, attempt ordering, or task inputs.

This addresses the process-random scoring seed documented in public
discussion `742027`.

## Candidate

Path:

`kaggle_kernels/candidate_arc2_koushik_v1_astra_structural_v23_stable_seed/`

Kernel:

`intoxicatinglips/arc2-koushik-v1-astra-structural-v23-stable-seed`

- notebook: `73,823` bytes;
- notebook SHA-256:
  `a300fdb6150c4fea542b1a739589e9d0d879826841c162fb5cf3bb5b7f1e01e4`;
- metadata SHA-256:
  `eb8dde565ccebcd9425f44b557b3d42c4a35a5c4ebe236e3e3d1e6607bfc0c5c`;
- manifest SHA-256:
  `08eb7fdf22a8699019e99362d5e671f86c2d55e5a74e741cc243d3b4bfaaf39c`.

## Evidence boundary

The control's public lineage records `33.89`, and the V23 structural expert
audit adds `+1.6667` task-normalized on the public-evaluation panel with two
exact gains and zero losses.

The stable-seed change is a determinism repair, not a claimed score gain. It
must be tested with a matched panel/dev before promotion.

No push, dev, scoring or upload was performed; explicit user approval is
required.
